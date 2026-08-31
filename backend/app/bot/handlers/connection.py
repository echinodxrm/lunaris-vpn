from aiogram import Router, types, F
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.models import User
from app.services.hiddify import HiddifyAPIClient
from app.core.config import settings # Предполагаем, что конфиги тут

router = Router()

# Инициализируем клиент (в реальном приложении это делается через Dependency Injection)
hiddify_client = HiddifyAPIClient(
    base_url=settings.HIDDIFY_BASE_URL, 
    admin_secret=settings.HIDDIFY_ADMIN_SECRET
)

@router.callback_query(F.data.startswith("os_"))
async def process_os_selection(callback: types.CallbackQuery, session: AsyncSession):
    """
    Обработка выбора операционной системы.
    Выдает инструкцию и персональную ссылку на конфиг.
    """
    os_type = callback.data.split("_")[1] # ios, android, windows, macos
    user_id = callback.from_user.id

    # 1. Получаем юзера и его UUID для Hiddify
    stmt = select(User).options(selectinload(User.subscription)).where(User.id == user_id)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not user.subscription or not user.subscription.is_active:
        await callback.answer("У вас нет активной подписки", show_alert=True)
        return

    # 2. Формируем ссылки
    # Ссылка на саму панель (Hiddify умеет отдавать конфиги по этой ссылке)
    sub_url = hiddify_client.get_subscription_link(user.subscription.hiddify_uuid)
    
    # Deep-link для автоматического импорта в приложение Hiddify
    # Этот формат заставляет приложение Hiddify открыться и добавить конфиг
    deep_link = f"hiddify://install-config?url={sub_url}"

    # 3. Тексты и ссылки на приложения
    os_configs = {
        "ios": {
            "name": "iOS (iPhone/iPad)",
            "app_store": "https://apps.apple.com/app/hiddify/id6473773752",
            "instruction": "1. Установите приложение из App Store.\n2. Нажмите кнопку «Добавить конфигурацию» ниже."
        },
        "android": {
            "name": "Android",
            "play_market": "https://play.google.com/store/apps/details?id=app.hiddify.com",
            "instruction": "1. Установите приложение из Google Play.\n2. Нажмите кнопку «Добавить конфигурацию» ниже."
        },
        "windows": {
            "name": "Windows",
            "download": "https://github.com/hiddify/hiddify-next/releases/latest/download/Hiddify-Windows-Setup-x64.exe",
            "instruction": "1. Скачайте и установите клиент.\n2. Нажмите кнопку ниже или скопируйте ссылку в приложение."
        },
        "macos": {
            "name": "macOS",
            "download": "https://github.com/hiddify/hiddify-next/releases/latest/download/Hiddify-MacOS.dmg",
            "instruction": "1. Установите клиент для Mac.\n2. Нажмите кнопку ниже для импорта настроек."
        }
    }

    config = os_configs.get(os_type)
    
    text = (
        f"<b>Подключение: {config['name']}</b>\n\n"
        f"{config['instruction']}\n\n"
        f"⏳ <b>Осталось подписки:</b> {user.subscription.days_left} дн.\n"
        f"🚀 <b>Лимит IP:</b> 3 (одновременно)"
    )

    builder = InlineKeyboardBuilder()
    
    # Кнопка для скачивания самого приложения (если его нет)
    app_link = config.get("app_store") or config.get("play_market") or config.get("download")
    builder.row(types.InlineKeyboardButton(text="📥 Скачать приложение", url=app_link))
    
    # ГЛАВНАЯ КНОПКА: Авто-импорт конфига
    builder.row(types.InlineKeyboardButton(text="⚡️ Добавить конфигурацию", url=deep_link))
    
    # Вспомогательные кнопки
    builder.row(
        types.InlineKeyboardButton(text="🔗 Скопировать ссылку", callback_data=f"copy_link_{user.subscription.hiddify_uuid}"),
        types.InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu")
    )

    await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data.startswith("copy_link_"))
async def process_copy_link(callback: types.CallbackQuery):
    """
    Выдает голую ссылку для ручного копирования (фоллбэк-вариант).
    """
    h_uuid = callback.data.split("_")[2]
    sub_url = hiddify_client.get_subscription_link(h_uuid)
    
    text = (
        "<b>Ваша персональная ссылка:</b>\n\n"
        f"<code>{sub_url}</code>\n\n"
        "Скопируйте её и вставьте в поле 'URL' или 'Subscription' в вашем приложении."
    )
    
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu"))
    
    await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")
    await callback.answer()