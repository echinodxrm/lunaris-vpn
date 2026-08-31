from datetime import datetime, timezone, timedelta
from aiogram import Router, types, F
from aiogram.filters import Command, CommandObject, BaseFilter
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.db.models import User, Subscription, Payment, PaymentStatus
from app.services.hiddify import HiddifyAPIClient
from app.core.config import settings

router = Router()
hiddify_client = HiddifyAPIClient(settings.HIDDIFY_BASE_URL, settings.HIDDIFY_ADMIN_SECRET)

class IsAdmin(BaseFilter):
    """
    Строгий фильтр доступа. 
    Пропускает только тех пользователей, чьи Telegram ID указаны в .env
    """
    async def __call__(self, message: types.Message) -> bool:
        return message.from_user.id in settings.ADMIN_IDS

# Изолируем весь роутер. Ни один обычный юзер не сможет даже случайно дернуть эти хэндлеры
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

@router.message(Command("admin"))
async def cmd_admin(message: types.Message, session: AsyncSession):
    """
    Главный дашборд администратора. Вычисляет метрики в реальном времени.
    """
    # 1. Оптимизированные запросы COUNT и SUM без выгрузки самих объектов в память
    total_users = await session.scalar(select(func.count(User.id)))
    
    active_subs = await session.scalar(
        select(func.count(Subscription.id)).where(Subscription.is_active == True)
    )
    
    # 2. Считаем доход (берем рублевые транзакции, которые хранятся в копейках)
    revenue_query = select(func.sum(Payment.amount)).where(
        Payment.status == PaymentStatus.SUCCESS,
        Payment.currency == "RUB"
    )
    total_revenue_cents = await session.scalar(revenue_query) or 0
    total_revenue = total_revenue_cents / 100

    text = (
        "👑 <b>Контроль LunarisVPN</b>\n\n"
        f"👥 <b>Пользователей в базе:</b> {total_users}\n"
        f"🟢 <b>Активных туннелей:</b> {active_subs}\n"
        f"💰 <b>Выручка (RUB):</b> {total_revenue:,.0f} ₽\n\n"
        "<b>Команды управления:</b>\n"
        "<code>/give [user_id] [дней]</code> — выдать или продлить\n"
        "<code>/ban [user_id]</code> — снести подписку (анти-абуз)"
    )
    
    await message.answer(text)

@router.message(Command("give"))
async def cmd_give_sub(message: types.Message, command: CommandObject, session: AsyncSession):
    """
    Ручная выдача или продление подписки.
    Формат: /give 123456789 30
    """
    if not command.args:
        await message.answer("⚠️ Использование: <code>/give [Telegram_ID] [Дней]</code>")
        return

    args = command.args.split()
    if len(args) != 2:
        await message.answer("⚠️ Ошибка формата. Пример: <code>/give 123456789 30</code>")
        return

    try:
        target_id = int(args[0])
        days = int(args[1])
    except ValueError:
        await message.answer("⚠️ ID и количество дней должны быть числами.")
        return

    # Запрашиваем юзера
    stmt = select(User).options(selectinload(User.subscription)).where(User.id == target_id)
    target_user = (await session.execute(stmt)).scalar_one_or_none()

    if not target_user:
        await message.answer(f"❌ Юзер {target_id} не найден в базе. Он должен нажать /start.")
        return

    now = datetime.now(timezone.utc)
    delta = timedelta(days=days)

    if target_user.subscription:
        # Продлеваем текущую
        target_user.subscription.end_date = max(target_user.subscription.end_date, now) + delta
        target_user.subscription.is_active = True
        await session.commit()
        await message.answer(f"✅ Подписка юзера {target_id} успешно продлена на {days} дн.")
    else:
        # Создаем новую через Hiddify API (лимит 3 устройства)
        h_uuid = await hiddify_client.create_user(tg_id=target_id, days=days)
        if not h_uuid:
            await message.answer("❌ Ошибка соединения с Hiddify API.")
            return

        new_sub = Subscription(
            user_id=target_id,
            hiddify_uuid=h_uuid,
            device_limit=3,
            start_date=now,
            end_date=now + delta,
            is_active=True
        )
        session.add(new_sub)
        await session.commit()
        await message.answer(f"✅ Доступ юзеру {target_id} выдан на {days} дн.")

@router.message(Command("ban"))
async def cmd_ban_user(message: types.Message, command: CommandObject, session: AsyncSession):
    """
    Полное аннулирование подписки с удалением из VPN-ядра.
    """
    if not command.args:
        await message.answer("⚠️ Использование: <code>/ban [Telegram_ID]</code>")
        return

    target_id = int(command.args)
    
    stmt = select(Subscription).where(Subscription.user_id == target_id)
    sub = (await session.execute(stmt)).scalar_one_or_none()

    if not sub or not sub.is_active:
        await message.answer("⚠️ У юзера нет активной подписки.")
        return

    # Удаляем из Hiddify, чтобы оборвать текущие сессии
    success = await hiddify_client.delete_user(sub.hiddify_uuid)
    
    if success:
        sub.is_active = False
        await session.commit()
        await message.answer(f"💀 Подписка юзера {target_id} уничтожена.")
    else:
        await message.answer("❌ Ошибка удаления в Hiddify. Проверьте сервер.")