import asyncio
import logging
from datetime import datetime, timezone, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy import select

from app.db.models import User, Subscription
from app.services.hiddify import HiddifyAPIClient
from app.core.config import settings

logger = logging.getLogger(__name__)

async def check_subscriptions(bot: Bot, session_pool: async_sessionmaker, hiddify: HiddifyAPIClient):
    """
    Главная фоновая задача. 
    Проверяет статусы подписок, рассылает пуши и удаляет неактивных.
    """
    logger.info("Starting subscription check job...")
    now = datetime.now(timezone.utc)
    
    # Временные рамки для пушей
    three_days_from_now = now + timedelta(days=3)
    one_day_from_now = now + timedelta(days=1)

    async with session_pool() as session:
        # Получаем все активные подписки
        stmt = select(Subscription).where(Subscription.is_active == True)
        result = await session.execute(stmt)
        active_subs = result.scalars().all()

        for sub in active_subs:
            try:
                days_left = (sub.end_date - now).days

                # 1. Сценарий: Подписка ИСТЕКЛА
                if now >= sub.end_date:
                    logger.info(f"User {sub.user_id} subscription expired. Revoking access.")
                    
                    # Удаляем из VPN-ядра (Hiddify)
                    success = await hiddify.delete_user(sub.hiddify_uuid)
                    if success:
                        sub.is_active = False
                        
                        # Уведомляем юзера
                        builder = InlineKeyboardBuilder()
                        builder.button(text="💳 Продлить доступ", callback_data="buy_menu")
                        
                        await send_safe_message(
                            bot, sub.user_id, 
                            "<b>Доступ приостановлен.</b>\n\n"
                            "Ваша подписка на LunarisVPN истекла. "
                            "Продлите её прямо сейчас, чтобы вернуть свободный интернет.",
                            builder.as_markup()
                        )
                    continue

                # 2. Сценарий: Осталось 3 дня (Мягкое напоминание)
                if 2 < (sub.end_date - now).days <= 3:
                    builder = InlineKeyboardBuilder()
                    builder.button(text="⚡️ Продлить в 1 клик", callback_data="buy_menu")
                    
                    await send_safe_message(
                        bot, sub.user_id,
                        "<b>Ваш доступ скоро закончится.</b>\n\n"
                        "Подписка на LunarisVPN истекает через <b>3 дня</b>. "
                        "Продлите её заранее, чтобы не остаться без связи.",
                        builder.as_markup()
                    )
                    
                # 3. Сценарий: Остался 1 день (Финальное предупреждение)
                elif 0 <= (sub.end_date - now).days <= 1:
                    builder = InlineKeyboardBuilder()
                    builder.button(text="⚡️ Продлить сейчас", callback_data="buy_menu")
                    
                    await send_safe_message(
                        bot, sub.user_id,
                        "⚠️ <b>Остался 1 день!</b>\n\n"
                        "Завтра ваш доступ к LunarisVPN будет приостановлен. "
                        "Продлите подписку в один клик.",
                        builder.as_markup()
                    )

            except Exception as e:
                # Изолируем ошибки конкретного юзера, чтобы цикл не прервался
                logger.error(f"Error processing subscription for user {sub.user_id}: {e}")

        # Сохраняем изменения (отключения) в БД
        await session.commit()
    logger.info("Subscription check job finished.")


async def send_safe_message(bot: Bot, user_id: int, text: str, markup=None):
    """Безопасная отправка сообщений с обработкой блокировок бота."""
    try:
        await bot.send_message(chat_id=user_id, text=text, reply_markup=markup)
    except TelegramForbiddenError:
        logger.warning(f"User {user_id} blocked the bot. Cannot send push.")
    except TelegramAPIError as e:
        logger.error(f"Failed to send message to {user_id}: {e}")


def setup_scheduler(bot: Bot, session_pool: async_sessionmaker, hiddify: HiddifyAPIClient) -> AsyncIOScheduler:
    """Инициализация и настройка планировщика."""
    scheduler = AsyncIOScheduler(timezone="UTC")
    
    # Добавляем задачу: запускать каждый день в 10:00 UTC (13:00 МСК)
    scheduler.add_job(
        check_subscriptions, 
        trigger='cron', 
        hour=10, 
        minute=0,
        kwargs={'bot': bot, 'session_pool': session_pool, 'hiddify': hiddify}
    )
    
    return scheduler