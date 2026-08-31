import asyncio
import logging
from typing import Callable, Dict, Any, Awaitable

from aiogram import Bot, Dispatcher, BaseMiddleware
from aiogram.types import TelegramObject
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

# Импортируем наши роутеры, сервисы и базу
from app.bot.handlers import main_menu, connection, payments, admin, errors
from app.core.config import settings
from app.core.scheduler import setup_scheduler
from app.services.hiddify import HiddifyAPIClient
from app.db.models import Base

# Настраиваем логирование уровня Senior (вывод в консоль + формат)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

class DbSessionMiddleware(BaseMiddleware):
    """
    Middleware для внедрения сессии БД в хэндлеры.
    Обеспечивает безопасное открытие и закрытие соединений.
    """
    def __init__(self, session_pool: async_sessionmaker):
        super().__init__()
        self.session_pool = session_pool

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        async with self.session_pool() as session:
            # Кладем сессию в data, откуда aiogram сам прокинет её в параметры хэндлера
            data["session"] = session
            try:
                return await handler(event, data)
            except Exception as e:
                # В случае ошибки откатываем транзакцию, чтобы не заблокировать таблицу
                await session.rollback()
                logger.error(f"Error handling update: {e}", exc_info=True)
                raise
            finally:
                # Гарантированное закрытие сессии
                await session.close()

async def main():
    """Точка входа в приложение."""
    logger.info("Starting LunarisVPN Bot Core...")

    # 1. Инициализация БД (Async PostgreSQL Engine)
    # Используем str() для конвертации PostgresDsn из pydantic в обычную строку
    # Замени блок создания engine на этот:
    engine = create_async_engine(
        settings.POSTGRES_URI,
        echo=False
    )
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    # ВАЖНО ДЛЯ ЛОКАЛЬНОГО ТЕСТА: Автоматическое создание таблиц
    # Если таблицы уже есть, он их просто пропустит. 
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables verified/created.")

    # 2. Инициализация Бота и Диспетчера
    # get_secret_value() нужен, так как токен защищен типом SecretStr в конфиге
    bot = Bot(
        token=settings.BOT_TOKEN.get_secret_value(), 
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher()

    # 3. Регистрация Middleware
    # Подключаем к обработчикам сообщений и callback-кнопок
    db_middleware = DbSessionMiddleware(session_pool=sessionmaker)
    dp.message.middleware(db_middleware)
    dp.callback_query.middleware(db_middleware)

    # 4. Подключение роутеров (хэндлеров) - Порядок имеет значение!
    dp.include_router(admin.router)       # Сначала админка (строгий фильтр)
    dp.include_router(main_menu.router)   # Затем главное меню
    dp.include_router(connection.router)  # Выдача конфигов
    dp.include_router(payments.router)    # Платежи
    dp.include_router(errors.router)      # Обработчик ошибок (ловит всё)

    # 5. Инициализация Hiddify API клиента и Планировщика (Cron)
    hiddify_client = HiddifyAPIClient(
        base_url=settings.HIDDIFY_BASE_URL,
        admin_secret=settings.HIDDIFY_ADMIN_SECRET.get_secret_value()
    )
    scheduler = setup_scheduler(bot, sessionmaker, hiddify_client)
    scheduler.start()
    logger.info("Scheduler started successfully.")

    # 6. Запуск Polling
    try:
        # Сбрасываем старые апдейты, чтобы бот не отвечал на то, что накопилось пока он был выключен
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        logger.info("Shutting down...")
        scheduler.shutdown()
        await engine.dispose()
        await bot.session.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped successfully.")