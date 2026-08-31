import logging
import asyncio
import random
import traceback
import aiohttp
from datetime import datetime, timezone, timedelta

from aiogram import Router, types, F, html, Bot
from aiogram.filters import CommandStart
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import FSInputFile, InputMediaPhoto, InlineKeyboardButton, LabeledPrice, PreCheckoutQuery
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters.callback_data import CallbackData

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from sqlalchemy.orm import selectinload


from app.db.models import User, Subscription

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

router = Router()


CORE_URL = "https://sub.servicelunaris.space"
ADMIN_TOKEN = "0megaCha0s#3"

KASPI_NUMBER = "+7k5"
KASPI_NAME = "Еk"

ADMIN_CHAT_ID = -1003813186347 

TARIFFS = {
    "1": {"name": "1 Месяц", "kzt": 600, "rub": 90, "stars": 75, "days": 30},
    "3": {"name": "3 Месяца", "kzt": 1600, "rub": 270, "stars": 170, "days": 90},
    "6": {"name": "6 Месяцев", "kzt": 3200, "rub": 540, "stars": 330, "days": 180},
}

ASSETS = {
    "active": "assets/lunaris_dashboard.png",
    "inactive": "assets/lunaris_logo.png",
    "about": "assets/lunaris_service.png",
    "promo": "assets/lunaris_promo.png",
    "instruction": "assets/lunaris_instruction.png",
    "device": "assets/lunaris_device.png",
    "help": "assets/lunaris_help.png", 
    "buysub": "assets/lunaris_buysub.png"
}

class PlatformCallback(CallbackData, prefix="os"):
    name: str 

async def safe_update_ui(message: types.Message, photo_path: str, text: str, markup):
   
    try:
        await message.edit_media(
            media=InputMediaPhoto(media=FSInputFile(photo_path), caption=text, parse_mode="HTML"),
            reply_markup=markup
        )
    except TelegramBadRequest as e:
        error_msg = str(e).lower()
        if "message is not modified" in error_msg:
            return  
        elif "there is no media in the message" in error_msg:
         
            try: await message.delete()
            except: pass
            await message.answer_photo(photo=FSInputFile(photo_path), caption=text, reply_markup=markup, parse_mode="HTML")
        else:

            try: await message.delete()
            except: pass
            await message.answer_photo(photo=FSInputFile(photo_path), caption=text, reply_markup=markup, parse_mode="HTML")

def generate_progress_bar(days_left: int, total_days: int = 30, length: int = 10) -> str:
    """Генерация OLED-friendly прогресс-бара."""
    if days_left <= 0: return "🌑" * length
    if days_left >= total_days: return "🌕" * length
    filled = int((days_left / total_days) * length)
    empty = length - filled
    return "🌕" * filled + "🌑" * empty

async def generate_lunaris_access(tg_id: int, days: int) -> tuple[str, str]:
    
    try:
        logger.info(f"🚀 Запрос к Lunaris Core для TG ID: {tg_id} на {days} дней")
        api_endpoint = f"{CORE_URL}/create"
        params = {"token": ADMIN_TOKEN}
        
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(api_endpoint, params=params, ssl=False) as response:
                if response.status == 200:
                    data = await response.json()
                    sub_url = data.get("subscription_url", "")
                    core_uuid = data.get("uuid", "")
                    logger.info(f"✅ Доступ успешно сгенерирован: {core_uuid}")
                    return sub_url, core_uuid
                else:
                    text = await response.text()
                    logger.error(f"❌ Core API Error {response.status}: {text}")
                    return "", ""

    except asyncio.TimeoutError:
        logger.error("⏳ Таймаут соединения с Lunaris Core")
        return "", ""
    except Exception as e:
        logger.error(f"💥 Критическая ошибка Core: {traceback.format_exc()}")
        return "", ""

async def get_main_menu_data(user_id: int, username: str, session: AsyncSession):
  
    stmt = select(User).options(selectinload(User.subscription)).where(User.id == user_id)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()

    if not user:
        user = User(id=user_id, username=username or f"user_{user_id}")
        session.add(user)
        await session.commit()
        await session.refresh(user, ['subscription'])

    builder = InlineKeyboardBuilder()
    now = datetime.now(timezone.utc)

    has_active_sub = False
    days_left = 0
    if user.subscription and user.subscription.end_date:
        end_d = user.subscription.end_date
        if end_d.tzinfo is None:
            end_d = end_d.replace(tzinfo=timezone.utc)
            
        if end_d > now:
            has_active_sub = True
            days_left = (end_d - now).days

    if has_active_sub:
        photo_path = ASSETS["active"]
        text = (
            "🌑 <b>LUNARIS</b> | <i>Панель управления</i> 💎\n\n"
            "Ваше соединение зашифровано. Цифровой след надежно скрыт 🌌\n\n"
            "<b>ПАРАМЕТРЫ ДОСТУПА:</b>\n"
            f"├ ⏳ <b>Остаток:</b> <code>{days_left} дн.</code>\n"
            "├ 🛡 <b>Шифрование:</b> <code>Reality + Hysteria2</code>\n"
            "└ ⚡ <b>Трафик:</b> <code>Unlimited Cloud</code>\n\n"
        )
     
        builder.button(text="⬇️ Скачать приложение", callback_data="download_apps")
        builder.button(text="👤 Мой профиль", callback_data="my_account")
        builder.button(text="📖 Техническая документация", callback_data="instruction")
        builder.button(text="👤 Реферальная система", callback_data="referral")
        builder.button(text="✨ Помощь и поддержка", callback_data="help")
        builder.adjust(1, 2, 1, 1)
        
    else:
        photo_path = ASSETS["inactive"]
        text = (
            "🌑 <b>LUNARIS</b> | <i>Приватный доступ</i>\n\n"
            "<b>Сеть:</b> <code>Активна</code>\n"
            "<b>Защита:</b> <code>Установлена</code>\n\n"
            "<b>Технологии обхода:</b>\n"
            "└ <code>VLESS • REALITY • HYSTERIA2</code>\n\n"
            "💠 <b>Узлы:</b> Оптимизированные каналы связи\n"
            "💠 <b>Приватность:</b> Полная маскировка трафика\n"
            "💠 <b>Доступ:</b> Стабильная работа 24/7\n\n"
            "▪ <i>Выберите сектор управления:</i>"
        )
        builder.button(text="💠 Оформить подписку", callback_data="buy_menu")

        if not user.subscription:
            builder.button(text="⚡ Тестовый доступ (2 дня)", callback_data="free_trial")

        builder.button(text="🔑 Промокод", callback_data="enter_promo")
        builder.button(text="🌐 О сервисе", callback_data="about")
        builder.button(text="📖 Техническая документация", callback_data="instruction")
        builder.button(text="✨ Помощь и поддержка", callback_data="help")
        builder.button(text="👤 Реферальная система", callback_data="referral")
   
        if not user.subscription:
            builder.adjust(1, 1, 2, 1, 2)
        else:
            builder.adjust(1, 2, 1, 2)

    return photo_path, text, builder.as_markup()


async def send_subscription_reminder(bot: Bot, session_factory):
    async with session_factory() as session:
        now = datetime.now(timezone.utc)

        stmt = (
            select(User)
            .outerjoin(User.subscription)
            .options(selectinload(User.subscription))
            .where(
                or_(
                    Subscription.id == None,           
                    Subscription.end_date < now      
                )
            )
        )
        
        result = await session.execute(stmt)
        users_to_remind = result.scalars().all()

        for user in users_to_remind:
            try:
                builder = InlineKeyboardBuilder()
                builder.button(text="💎 Приобрести подписку", callback_data="buy_menu")
                builder.button(text="✨ Помощь и поддержка", callback_data="help")
                builder.adjust(1)

                await bot.send_photo(
                    chat_id=user.id,
                    photo=ASSETS["inactive"],
                    caption=(
                        "🌑 <b>LUNARIS</b> | <i>Системный статус</i>\n\n"
                        "Заметили, что у вас сейчас нет активного ключа. ⚠️\n\n"
                        "Ваше соединение больше не зашифровано, а доступ к приватным узлам ограничен. Цифровой след остается открытым.\n\n"
                        "⚙️ <b>Планируете восстановить защиту и продлить подписку?</b>\n\n"
                        "▪ <i>Выберите сектор управления для активации:</i>"
                    ),
                    reply_markup=builder.as_markup(),
                    parse_mode="HTML"
                )
                
               
                await asyncio.sleep(0.05) 

            except Exception as e:
               
                print(f"Ошибка отправки для {user.id}: {e}")
                continue
@router.message(CommandStart())
async def cmd_start(message: types.Message, session: AsyncSession):
    photo_path, text, keyboard = await get_main_menu_data(
        user_id=message.from_user.id,
        username=message.from_user.username,
        session=session
    )
    try:
        await message.answer_photo(photo=FSInputFile(photo_path), caption=text, reply_markup=keyboard, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Fallback to text on Start: {e}")
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

@router.callback_query(F.data == "back_to_main")
async def process_back_to_main(callback: types.CallbackQuery, session: AsyncSession):
    photo_path, text, keyboard = await get_main_menu_data(
        user_id=callback.from_user.id, 
        username=callback.from_user.username, 
        session=session
    )
    await safe_update_ui(callback.message, photo_path, text, keyboard)
    await callback.answer()

@router.callback_query(F.data == "my_account")
async def process_my_account(callback: types.CallbackQuery, session: AsyncSession):
    user_id = callback.from_user.id
    photo_path = ASSETS["active"]
    
    stmt = select(Subscription).where(Subscription.user_id == user_id)
    result = await session.execute(stmt)
    sub = result.scalar_one_or_none()

    now = datetime.now(timezone.utc)
    
    end_d = sub.end_date if sub and sub.end_date else None
    if end_d and end_d.tzinfo is None:
        end_d = end_d.replace(tzinfo=timezone.utc)

    if not sub or not end_d or end_d < now:
        await callback.answer("⚠️ У вас нет активной подписки.", show_alert=True)
        return

    days_left = (end_d - now).days
    user_key = getattr(sub, 'link', "❌ Ключ не найден.")
    end_date_str = end_d.strftime("%d.%m.%Y %H:%M")
    p_bar = generate_progress_bar(days_left, 30, 12)

    text = (
        "🌑 <b>LUNARIS</b> | <i>Личный кабинет</i>\n\n"
        f"<b>ID Пользователя:</b> <code>{user_id}</code>\n"
        f"<b>Доступ до:</b> <code>{end_date_str}</code>\n"
        f"<b>Остаток:</b> <code>{days_left} дн.</code>\n\n"
        f"<code>{p_bar}</code>\n\n"
        "<b>Ключ доступа:</b>\n"
        "<i>Нажмите, чтобы скопировать:</i>\n"
        f"<code>{user_key}</code>\n\n"
        "⚙️ <i>Лимит: 3 активные сессии на один ID.</i>"
    )

    builder = InlineKeyboardBuilder()
    builder.button(text="⬇️ Инструкция и Приложения", callback_data="instruction")
    builder.button(text="💳 Продлить подписку", callback_data="buy_menu")
    builder.button(text="« Вернуться в меню", callback_data="back_to_main")
    builder.adjust(1)

    await safe_update_ui(callback.message, photo_path, text, builder.as_markup())
    await callback.answer()

@router.callback_query(F.data == "about")
async def process_about(callback: types.CallbackQuery):
    photo_path = ASSETS["about"]
    text = (
        "🌑 <b>LUNARIS | <i>Доступ к сети</i></b>\n\n"
        "<b>Приватный доступ в сеть.</b>\n"
        "Без цензуры, ограничений и лишнего шума.\n\n"
        "● <b>Протоколы:</b> Reality + Hysteria2\n"
        "● <b>Приватность:</b> Полное отсутствие логов\n"
        "● <b>Скорость:</b> Прямые каналы до 1 Гбит/с\n"
        "● <b>Совместимость:</b> iOS, Android, PC, macOS\n\n"
        "⚙️ <i>Инструмент, который просто выполняет свою работу.</i>"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="« Вернуться", callback_data="back_to_main")
    
    await safe_update_ui(callback.message, photo_path, text, builder.as_markup())
    await callback.answer()

APPS_REGISTRY = {
    "ios": {
        "title": "🍎 iOS",
        "clients": {
            "Hiddify (Рекомендуем ⚡️)": "https://apps.apple.com/us/app/hiddify-proxy-vpn/id6474665438",
            "Happ": "https://apps.apple.com/ru/app/happ-proxy-utility-plus/id6746188973",
            "V2Box": "https://apps.apple.com/us/app/v2box-v2ray-client/id6446814690"
        }
    },
    "android": {
        "title": "🤖 Android",
        "clients": {
            "Hiddify (Рекомендуем ⚡️)": "https://play.google.com/store/apps/details?id=app.hiddify.com",
            "v2rayNG": "https://play.google.com/store/apps/details?id=com.v2ray.ang"
        }
    },
    "windows": {
        "title": "💻 Windows",
        "clients": {
            "Hiddify (Рекомендуем ⚡️)": "https://github.com/hiddify/hiddify-next/releases/latest",
            "v2rayN": "https://github.com/2dust/v2rayN/releases/latest"
        }
    },
    "macos": {
        "title": "⚙️ macOS",
        "clients": {
            "Hiddify (Рекомендуем ⚡️)": "https://github.com/hiddify/hiddify-next/releases/latest",
            "V2Box": "https://apps.apple.com/us/app/v2box-v2ray-client/id6446814690",
            "FoXray": "https://apps.apple.com/us/app/foxray/id6448898396"
        }
    }
}

@router.callback_query(F.data == "help")
async def help_handler(callback: types.CallbackQuery):
    photo_path = ASSETS["help"]
    help_text = (
        "🌑 <b>Центр поддержки LUNARIS</b> ✨\n\n"
        "Остались вопросы по настройке или возникли трудности с подключением?\n\n"
        "Наша техподдержка всегда на связи, чтобы помочь тебе вернуться в сеть. 🌐\n\n"
        "<b>Контакт для связи:</b> <code>@echinodxrm</code>\n"
        "<i>Среднее время ответа: ~15 минут</i>"
    )
    
    kb = InlineKeyboardBuilder()
    kb.button(text="👨‍💻 Написать оператору", url="https://t.me/echinodxrm")
    kb.button(text="⬅️ Назад в меню", callback_data="back_to_main") 
    kb.adjust(1)

   
    await safe_update_ui(callback.message, photo_path, help_text, kb.as_markup())
    await callback.answer()

@router.callback_query(F.data == "instruction")
async def process_instruction(callback: types.CallbackQuery):
    photo_path = ASSETS["device"]
    text = (
        "🌑 <b>LUNARIS</b> | <i>Доступ к сети</i>\n\n"
        "<b>1. Клиент</b>\n"
        "Установите приложение Hiddify (Happ, v2rayN) для вашего устройства.\n\n"
        "<b>2. Ключ</b>\n"
        "Скопируйте вашу уникальную ссылку-подписку в разделе «👤 Профиль».\n\n"
        "<b>3. Подключение</b>\n"
        "Откройте Hiddify ➔ <b>+</b> (Добавить) ➔ <b>Импорт из буфера</b> ➔ <b>Подключить</b> ⚡️"
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="⚡️ Скачать клиенты", callback_data="download_apps")
    builder.button(text="« Главное меню", callback_data="back_to_main")
    builder.adjust(1)
    
    await safe_update_ui(callback.message, photo_path, text, builder.as_markup())
    await callback.answer()

@router.callback_query(F.data == "download_apps")
async def select_platform(callback: types.CallbackQuery):
    photo_path = ASSETS["instruction"]
    text = (
        "🌑 <b>LUNARIS</b> | <i>Выбор платформы</i>\n\n"
        "Укажите вашу операционную систему."
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="🍎 iOS", callback_data=PlatformCallback(name="ios").pack())
    builder.button(text="🤖 Android", callback_data=PlatformCallback(name="android").pack())
    builder.button(text="💻 Windows", callback_data=PlatformCallback(name="windows").pack())
    builder.button(text="⚙️ macOS", callback_data=PlatformCallback(name="macos").pack())
    builder.button(text="« Назад", callback_data="instruction")
    builder.adjust(2, 2, 1)
    
    await safe_update_ui(callback.message, photo_path, text, builder.as_markup())
    await callback.answer()

@router.callback_query(PlatformCallback.filter())
async def show_apps_for_platform(callback: types.CallbackQuery, callback_data: PlatformCallback):
    os_name = callback_data.name
    platform_data = APPS_REGISTRY.get(os_name)
    
    if not platform_data:
        await callback.answer("Платформа не найдена", show_alert=True)
        return

    photo_path = ASSETS["instruction"]
    text = (
        f"🌑 <b>LUNARIS</b> | <i>Клиенты для {platform_data['title']}</i>\n\n"
        "Выберите приложение. Мы рекомендуем <b>Hiddify</b> для максимальной стабильности протокола VLESS/Reality.\n\n"
        "<i>Для гиков доступны классические клиенты v2ray.</i>"
    )
    
    builder = InlineKeyboardBuilder()
    for app_name, app_link in platform_data["clients"].items():
        builder.button(text=app_name, url=app_link)
        
    builder.button(text="« К выбору платформы", callback_data="download_apps")
    builder.adjust(1)
    
    await safe_update_ui(callback.message, photo_path, text, builder.as_markup())
    await callback.answer()

@router.callback_query(F.data == "free_trial")
async def process_free_trial(callback: types.CallbackQuery, session: AsyncSession):
    user_id = callback.from_user.id
    
    stmt = select(Subscription).where(Subscription.user_id == user_id)
    result = await session.execute(stmt)
    existing_sub = result.scalar_one_or_none()

    if existing_sub:
        await callback.answer("❌ Вы уже использовали пробный период.", show_alert=True)
        return

    days = 2
    sub_link, core_uuid = await generate_lunaris_access(user_id, days)
    
    if not sub_link:
        await callback.answer("❌ Сервер временно недоступен. Повторите попытку позже.", show_alert=True)
        return

    now = datetime.now(timezone.utc)
    new_sub = Subscription(
        user_id=user_id,
        is_active=True,
        start_date=now,
        end_date=now + timedelta(days=days),
        link=sub_link,
        hiddify_uuid=core_uuid
    )

    session.add(new_sub)
    await session.commit()

    text = (
        "🎉 <b>Пробный период активирован!</b>\n\n"
        "Вам начислен VIP-доступ на 2 дня (Лимит: 10 ГБ).\n"
        "Ваша ссылка на подписку:\n\n"
        f"<code>{sub_link}</code>\n\n"
        "Скопируйте её и вставьте в приложение Hiddify."
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="⬇️ Скачать приложения", callback_data="download_apps")
    builder.button(text="« В главное меню", callback_data="back_to_main")
    builder.adjust(1)
    
    await safe_update_ui(callback.message, ASSETS["active"], text, builder.as_markup())
    await callback.answer("VIP-доступ получен!", show_alert=False)

@router.callback_query(F.data == "buy_menu")
async def process_buy_menu(callback: types.CallbackQuery):
    photo_path = ASSETS["buysub"]
    text = (
        "🌑 <b>LUNARIS</b> | <i>Тарифные планы</i> 💳\n\n"
        "Выберите период подписки. Доступ сразу на 3 устройствах 📱💻\n\n"
    )
    
    for key, data in TARIFFS.items():
        text += f"🚀 <b>{data['name']}</b> — {data['kzt']} ₸ / {data['rub']} ₽ / {data['stars']} ⭐️\n"
        
    text += "\n👇 <i>Выберите подходящий тариф:</i>"

    builder = InlineKeyboardBuilder()
    builder.button(text="1 Месяц", callback_data="select_period_1")
    builder.button(text="3 Месяца (-10%)", callback_data="select_period_3")
    builder.button(text="6 Месяцев (-15%)", callback_data="select_period_6")
    builder.button(text="« Назад", callback_data="back_to_main")
    builder.adjust(1)
    
    await safe_update_ui(callback.message, photo_path, text, builder.as_markup())
    await callback.answer()

@router.callback_query(F.data.startswith("select_period_"))
async def process_select_method(callback: types.CallbackQuery):
    period = callback.data.split("_")[2]
    photo_path = ASSETS["inactive"]
    tariff = TARIFFS.get(period, TARIFFS["1"])
    
    text = (
        "🌑 <b>LUNARIS</b> | <i>Способ оплаты</i> 💸\n\n"
        f"Вы выбрали подписку: <b>{tariff['name']}</b>\n"
        f"Сумма: <b>{tariff['kzt']} ₸</b> / <b>{tariff['stars']} ⭐️</b>\n\n"
        "Каким способом вам удобнее оплатить?"
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="🟢 Kaspi.kz (Тенге)", callback_data=f"pay_kaspi_{period}")
    builder.button(text="💳 FreeKassa", callback_data=f"pay_rub_stub")
    builder.button(text="⭐ Telegram Stars", callback_data=f"pay_stars_{period}") 
    builder.button(text="🪙 Crypto", callback_data=f"pay_crypto") 
    builder.button(text="« Назад к тарифам", callback_data="buy_menu")
    builder.adjust(1)
    
    await safe_update_ui(callback.message, photo_path, text, builder.as_markup())
    await callback.answer()

@router.callback_query(F.data == "pay_rub_stub")
async def payment_stubs(callback: types.CallbackQuery):
    await callback.answer("⚙️ Данный метод оплаты в процессе подключения. Используйте Kaspi или Telegram Stars.", show_alert=True)

@router.callback_query(F.data == "pay_crypto")
async def payment_crypto_stubs(callback: types.CallbackQuery):
    await callback.answer("⚙️ Данный метод оплаты в процессе подключения. Используйте Kaspi или Telegram Stars.", show_alert=True)

@router.callback_query(F.data.startswith("pay_stars_"))
async def process_pay_stars(callback: types.CallbackQuery):
    period = callback.data.split("_")[2]
    tariff = TARIFFS.get(period, TARIFFS["1"])
    
    prices = [LabeledPrice(label=f"VPN {tariff['name']}", amount=tariff["stars"])]
    
    try:
        await callback.message.answer_invoice(
            title=f"Подписка Lunaris VPN",
            description=f"Премиум доступ на {tariff['name']}. Безлимитный трафик и высокая скорость 🚀",
            payload=f"stars_sub_{period}_{callback.from_user.id}",
            provider_token="", 
            currency="XTR",
            prices=prices
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка при выставлении счета Telegram Stars: {e}")
        await callback.answer("Ошибка платежной системы. Попробуйте позже.", show_alert=True)

@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)

@router.message(F.successful_payment)
async def process_successful_payment(message: types.Message, session: AsyncSession):
    payload = message.successful_payment.invoice_payload
    if payload.startswith("stars_sub_"):
        data_parts = payload.split("_")
        months = data_parts[2]
        target_user_id = message.from_user.id
        
        tariff = TARIFFS.get(months, TARIFFS["1"])
        days_to_add = tariff["days"]
        
        stmt = select(Subscription).where(Subscription.user_id == target_user_id)
        result = await session.execute(stmt)
        sub = result.scalar_one_or_none()
        
        now = datetime.now(timezone.utc)
        real_link = ""
        
        if sub:
            end_d = sub.end_date
            if end_d and end_d.tzinfo is None:
                end_d = end_d.replace(tzinfo=timezone.utc)
                
            if end_d and end_d > now:
                sub.end_date = end_d + timedelta(days=days_to_add)
            else:
                sub.end_date = now + timedelta(days=days_to_add)
                sub.start_date = now
                
            sub.is_active = True
            
            # Проверка формата подписки
            if not sub.link or "http" not in sub.link:
                real_link, core_uuid = await generate_lunaris_access(target_user_id, days_to_add)
                sub.link = real_link
                sub.hiddify_uuid = core_uuid
            else:
                real_link = sub.link
        else:
            real_link, core_uuid = await generate_lunaris_access(target_user_id, days_to_add)
            if not real_link:
                await message.answer("⚠️ Оплата прошла, но произошла ошибка генерации ключа. Обратитесь в поддержку.")
                return
                
            new_sub = Subscription(
                user_id=target_user_id,
                is_active=True,
                start_date=now,
                end_date=now + timedelta(days=days_to_add),
                link=real_link,
                hiddify_uuid=core_uuid
            )
            session.add(new_sub)
            
        await session.commit()
        
        user_msg = (
            "⭐️ <b>ОПЛАТА УСПЕШНО ЗАВЕРШЕНА!</b>\n\n"
            "Ваша подписка автоматически активирована!\n\n"
            "<b>Ваша ссылка-подписка:</b>\n"
            f"<code>{real_link}</code>\n\n"
            "1️⃣ Скопируйте ссылку.\n"
            "2️⃣ Откройте Hiddify.\n"
            "3️⃣ Нажмите «+» и выберите «Импорт из буфера обмена».\n\n"
            "<i>Приятного пользования свободным интернетом!</i> 🌌"
        )
        user_builder = InlineKeyboardBuilder()
        user_builder.button(text="👤 Перейти в личный кабинет", callback_data="my_account")
        
        await message.answer(user_msg, reply_markup=user_builder.as_markup(), parse_mode="HTML")
        
        try:
            safe_name = html.quote(message.from_user.full_name)
            admin_msg = (
                f"<b>Автоматическая покупка (TELEGRAM STARS)</b>\n\n"
                f"Клиент: <b>{safe_name}</b>\n"
                f"ID: <code>{target_user_id}</code>\n"
                f"Тариф: <b>{tariff['name']}</b> ({tariff['stars']} ⭐️)\n"
                f"<i>Подписка выдана ботом автоматически.</i>"
            )
            await message.bot.send_message(chat_id=ADMIN_CHAT_ID, text=admin_msg, parse_mode="HTML")
        except Exception as e:
            logger.error(f"Failed to notify admin: {e}")

@router.callback_query(F.data.startswith("pay_kaspi_"))
async def process_pay_kaspi(callback: types.CallbackQuery):
    months = callback.data.split("_")[2]
    tariff = TARIFFS.get(months, TARIFFS["1"])
    photo_path = ASSETS["inactive"]
    unique_code = f"LN-{random.randint(10000, 99999)}"

    text = (
        "🌑 <b>LUNARIS</b> | <i>Оплата Kaspi</i> 🟢\n\n"
        f"💳 <b>Сумма к оплате:</b> <code>{tariff['kzt']} ₸</code>\n\n"
        "<b>Инструкция:</b>\n"
        f"1. Переведите сумму на номер: <code>{KASPI_NUMBER}</code> ({KASPI_NAME})\n"
        f"2. <b>ОБЯЗАТЕЛЬНО</b> укажите этот код в сообщении к переводу:\n\n"
        f" <code>{unique_code}</code> \n\n"
        "<i>Без этого кода система не сможет найти ваш платеж!</i>\n"
        "После перевода нажмите кнопку ниже👇"
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Я оплатил", callback_data=f"check_{unique_code}_{months}")
    builder.button(text="« Отмена", callback_data="buy_menu")
    builder.adjust(1)
    
    await safe_update_ui(callback.message, photo_path, text, builder.as_markup())
    await callback.answer()


@router.callback_query(F.data == "referral")
async def referral_main(callback: types.CallbackQuery):
    ref_count = 0  # Например: await db.get_ref_count(callback.from_user.id)
    ref_bonus_days = 0 
    photo_path = ASSETS.get("promo", ASSETS["active"])
    
    text_ref_main = (
        "🌑 <b>LUNARIS</b> | <i>Партнерский сектор</i>\n\n"
        "<b>Ваш текущий прогресс:</b>\n"
        f"├ Привлечено агентов: <code>{ref_count}</code>\n"
        f"├ Получено бонусов: <code>+{ref_bonus_days} дн.</code>\n"
        "└ Статус системы: <code>Синхронизация...</code>\n\n"
        "<b>Узлы управления:</b>\n\n"
        "💠 <code>Условия</code>\n"
        "Изучите регламент начисления времени за расширение сети.\n\n"
        "💠 <code>Ссылка</code>\n"
        "Получите персональный ключ для регистрации новых участников.\n\n"
        "▪ <i>Используйте панель ниже для навигации по сектору:</i>"
    )

    builder = InlineKeyboardBuilder()
    builder.button(text="📜 Условия", callback_data="ref_rules")
    builder.button(text="🔗 Получить ссылку", callback_data="ref_get_link")
    builder.button(text="🔙 Назад", callback_data="back_to_main") # Изменил на верный коллбек
    builder.adjust(1)

    await safe_update_ui(callback.message, photo_path, text_ref_main, builder.as_markup())
    await callback.answer()


@router.callback_query(F.data == "ref_rules")
async def referral_rules(callback: types.CallbackQuery):
    photo_path = ASSETS.get("promo", ASSETS["active"])
    text_rules = (
        "🌑 <b>LUNARIS</b> | <i>Регламент: Условия</i>\n\n"
        "Приглашайте новых участников и получайте дополнительное время доступа к сети за их активность:\n\n"
        "🎁 <b>Бонусы за активацию:</b>\n"
        "├ Друг купил 1 мес. ⚡ Вам <code>+5 дней</code>\n"
        "├ Друг купил 3 мес. ⚡ Вам <code>+14 дней</code>\n"
        "└ Друг купил 6 мес. ⚡ Вам <code>+30 дней</code>\n\n"
        "🛡 <b>Старт:</b> При первой регистрации по вашей ссылке оба участника получают <code>+24 часа</code>.\n\n"
        "▪ <i>Начисления происходят в автоматическом режиме.</i>"
    )

    builder = InlineKeyboardBuilder()
    builder.button(text="🧬 Активировать доступ", callback_data="ref_get_link")
    builder.button(text="🔙 Назад", callback_data="referral")
    builder.adjust(1)

    await safe_update_ui(callback.message, photo_path, text_rules, builder.as_markup())
    await callback.answer()


@router.callback_query(F.data == "ref_get_link")
async def referral_link(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    ref_count = 0
    photo_path = ASSETS.get("promo", ASSETS["active"])
    
    text_link = (
        "🌑 <b>LUNARIS</b> | <i>Регламент: Ссылка</i>\n\n"
        "<b>Ваш статус:</b> <code>Агент сети</code>\n"
        f"<b>Привлечено участников:</b> <code>{ref_count}</code>\n\n"
        "🔗 <b>Ваша персональная ссылка:</b>\n"
        f"<code>https://t.me/LunarisVPN_bot?start={user_id}</code>\n\n"
        "▪ <i>Используйте ссылку для масштабирования вашей ветки доступа.</i>"
    )

    builder = InlineKeyboardBuilder()
    builder.button(
        text="📤 Поделиться", 
        switch_inline_query=f"\nЗабирай доступ к LUNARIS (+24ч бонусом).\nСсылка: https://t.me/LunarisVPN_bot?start={user_id}"
    )
    builder.button(text="🔙 Назад", callback_data="referral")
    builder.adjust(1)

    await safe_update_ui(callback.message, photo_path, text_link, builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("check_"))
async def process_check_payment(callback: types.CallbackQuery):
    data_parts = callback.data.split("_")
    unique_code = data_parts[1]
    months = data_parts[2]
    user = callback.from_user
    tariff = TARIFFS.get(months, TARIFFS["1"])
    photo_path = ASSETS["inactive"]
    
    safe_name = html.quote(user.full_name)
    safe_username = f"@{user.username}" if user.username else "Скрыт"
    
    admin_msg = (
        f" <b>Заявка на оплату</b> \n\n"
        f" Клиент: <b>{safe_name}</b> ({safe_username})\n"
        f" ID: <code>{user.id}</code>\n"
        f" Тариф: <b>{tariff['name']}</b> ({tariff['kzt']} ₸)\n"
        f" Код из Kaspi: <b>{unique_code}</b>\n\n"
        f"<i>Проверь Каспи. Если деньги пришли, нажми кнопку:</i>"
    )
    
    admin_builder = InlineKeyboardBuilder()
    admin_builder.button(text="✅ Выдать подписку", callback_data=f"admin_approve_{user.id}_{months}")
    admin_builder.button(text="❌ Отклонить", callback_data=f"admin_decline_{user.id}")
    admin_builder.adjust(2)

    try:
        await callback.bot.send_message(chat_id=ADMIN_CHAT_ID, text=admin_msg, reply_markup=admin_builder.as_markup(), parse_mode="HTML")
    except Exception as e:
        logger.error(f"Не удалось отправить алерт админу: {e}")

    text = (
        "🌑 <b>LUNARIS</b> | <i>Проверка платежа</i> ⏳\n\n"
        "⏳ <b>Ваш платеж проверяется.</b>\n\n"
        "Обычно зачисление занимает от 1 до 5 минут. "
        "Как только оплата подтвердится, бот пришлет вам уведомление и ссылку доступа автоматически."
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="Вернуться в меню", callback_data="back_to_main")

    await safe_update_ui(callback.message, photo_path, text, builder.as_markup())
    await callback.answer("Заявка отправлена на проверку", show_alert=False)

@router.callback_query(F.data.startswith("admin_approve_"))
async def admin_approve(callback: types.CallbackQuery, session: AsyncSession):
    if str(callback.message.chat.id) != str(ADMIN_CHAT_ID): 
        return

    data = callback.data.split("_")
    target_user_id = int(data[2])
    months = str(data[3])
    tariff = TARIFFS.get(months, TARIFFS["1"])
    days_to_add = tariff["days"]
    
    stmt = select(Subscription).where(Subscription.user_id == target_user_id)
    result = await session.execute(stmt)
    sub = result.scalar_one_or_none()
    
    now = datetime.now(timezone.utc)
    real_link = ""
    
    if sub:
        end_d = sub.end_date
        if end_d and end_d.tzinfo is None:
            end_d = end_d.replace(tzinfo=timezone.utc)
            
        if end_d and end_d > now:
            sub.end_date = end_d + timedelta(days=days_to_add)
        else:
            sub.end_date = now + timedelta(days=days_to_add)
            sub.start_date = now
            
        sub.is_active = True
        
        if not sub.link or "http" not in sub.link:
            real_link, core_uuid = await generate_lunaris_access(target_user_id, days_to_add)
            sub.link = real_link
            sub.hiddify_uuid = core_uuid
        else:
            real_link = sub.link
    else:
        real_link, core_uuid = await generate_lunaris_access(target_user_id, days_to_add)
        if not real_link:
            await callback.answer("Ошибка генерации подписки.", show_alert=True)
            return
            
        new_sub = Subscription(
            user_id=target_user_id,
            is_active=True,
            start_date=now,
            end_date=now + timedelta(days=days_to_add),
            link=real_link,
            hiddify_uuid=core_uuid
        )
        session.add(new_sub)
        
    await session.commit()
        
    user_msg = (
        "🌑 <b>LUNARIS</b> | <i>Доступ активирован</i>\n\n"
        "✅ <b>Платеж подтвержден</b>\n"
        "Система успешно верифицировала транзакцию. Ваша подписка обновлена.\n\n"
        "<b>Ваш ключ доступа:</b>\n"
        "<i>Нажмите для копирования:</i>\n\n"
        f"<code>{real_link}</code>\n\n"
        "🌌 <i>Свободный интернет включен. Приятного пользования.</i>"
    )
    user_builder = InlineKeyboardBuilder()
    user_builder.button(text="⬇️ Инструкция и Приложения", callback_data="instruction")
    user_builder.button(text="👤 Перейти в личный кабинет", callback_data="my_account")
    user_builder.adjust(1)
    
    try:
        await callback.bot.send_message(chat_id=target_user_id, text=user_msg, reply_markup=user_builder.as_markup(), parse_mode="HTML")
    except Exception as e:
        logger.error(f"Failed to notify user {target_user_id}: {e}")

    try:
        original_text = callback.message.text or callback.message.caption or "Заявка"
        await callback.message.edit_text(text=f"{original_text}\n\n🟢 <b>Одобрено и выдано</b>", reply_markup=None, parse_mode="HTML")
    except Exception:
        await callback.message.delete()
        await callback.message.answer("🟢 Заявка одобрена и подписка выдана пользователю.")
        
    await callback.answer("Успешно!")

@router.callback_query(F.data.startswith("admin_decline_"))
async def admin_decline(callback: types.CallbackQuery):
    if str(callback.message.chat.id) != str(ADMIN_CHAT_ID): 
        return

    target_user_id = int(callback.data.split("_")[2])

    try:
        await callback.bot.send_message(
            chat_id=target_user_id, 
            text="❌ <b>Оплата не найдена.</b>\n\nВаша заявка отклонена. Если произошла ошибка, пожалуйста, обратитесь в поддержку.",
            parse_mode="HTML"
        )
    except Exception: pass

    try:
        original_text = callback.message.text or callback.message.caption or "Заявка"
        await callback.message.edit_text(text=f"{original_text}\n\n🔴 <b>ОТКЛОНЕНО</b>", reply_markup=None, parse_mode="HTML")
    except Exception:
        await callback.message.delete()
        await callback.message.answer("🔴 Заявка отклонена.")
        
    await callback.answer("Отклонено.")