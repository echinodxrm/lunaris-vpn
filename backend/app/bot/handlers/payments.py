import uuid
import random
import logging
from datetime import datetime, timezone, timedelta
from aiogram import Router, Bot, F, types
from aiogram.types import LabeledPrice, PreCheckoutQuery, SuccessfulPayment
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import FSInputFile, InputMediaPhoto
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.models import User, Subscription, Payment, PaymentStatus
from app.services.hiddify import HiddifyAPIClient
from app.core.config import settings

router = Router()

hiddify_client = HiddifyAPIClient(settings.HIDDIFY_BASE_URL, settings.HIDDIFY_ADMIN_SECRET)

KASPI_NUMBER = "i"
KASPI_NAME = "t."


TARIFFS = {
    "3": {"name": "3 устройства", "stars": 75,  "kzt": 750,  "rub": 149, "days": 30},
    "5": {"name": "5 устройств", "stars": 115, "kzt": 1150, "rub": 229, "days": 30},
    "7": {"name": "7 устройств", "stars": 150, "kzt": 1500, "rub": 299, "days": 30},
    "9": {"name": "9 устройств", "stars": 175, "kzt": 1750, "rub": 349, "days": 30},
}

@router.callback_query(F.data == "buy_menu")
async def process_buy_menu(callback: types.CallbackQuery):
    photo_path = "assets/lunaris_pokypka.png"
    text = (
        "🌑 <b>L U N A R I S</b> | <i>Тарифы</i> 💳\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "Одна подписка для всех ваших устройств. "
        "Без ограничений по скорости и трафику."
    )
    
    builder = InlineKeyboardBuilder()
    for devices, data in TARIFFS.items():

        btn_text = f"{data['name']} — {data['rub']} ₽ / {data['kzt']} ₸"
        builder.row(types.InlineKeyboardButton(
            text=btn_text, 
            callback_data=f"select_method_{devices}"
        ))
        
    builder.row(types.InlineKeyboardButton(text="« Назад в меню", callback_data="back_to_main"))
    
    try:
        await callback.message.edit_media(
            media=InputMediaPhoto(media=FSInputFile(photo_path), caption=text, parse_mode="HTML"),
            reply_markup=builder.as_markup()
        )
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("select_method_"))
async def process_select_method(callback: types.CallbackQuery):
    photo_path = "assets/lunaris_pokypka.png"
    devices = callback.data.split("_")[2]
    tariff = TARIFFS[devices]
    
    text = (
        "🌑 <b>L U N A R I S</b> | <i>Оплата</i> 💸\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>Тариф:</b> {tariff['name']} на {tariff['days']} дней\n\n"
        "Выберите удобный способ оплаты:"
    )
    
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(
        text=f"💳 Банковская карта ({tariff['rub']} ₽)", 
        callback_data=f"pay_rub_{devices}"
    ))
    builder.row(types.InlineKeyboardButton(
        text=f"⭐️ Telegram Stars ({tariff['stars']} XTR)", 
        callback_data=f"pay_stars_{devices}"
    ))
    builder.row(types.InlineKeyboardButton(
        text=f"🟢 Kaspi KZ ({tariff['kzt']} ₸)", 
        callback_data=f"pay_kaspi_{devices}"
    ))
    builder.row(types.InlineKeyboardButton(text="« Назад к тарифам", callback_data="buy_menu"))
    
    try:
        await callback.message.edit_media(
            media=InputMediaPhoto(media=FSInputFile(photo_path), caption=text, parse_mode="HTML"),
            reply_markup=builder.as_markup()
        )
    except Exception:
        pass
    await callback.answer()

@router.callback_query(F.data.startswith("pay_kaspi_"))
async def process_pay_kaspi(callback: types.CallbackQuery):
    photo_path = "assets/lunaris_pokypka.png"
    devices = callback.data.split("_")[2]
    tariff = TARIFFS[devices]
    
    unique_code = f"LN-{random.randint(10000, 99999)}"

    text = (
        "🌑 <b>L U N A R I S</b> | <i>Оплата Kaspi</i>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💳 <b>Сумма к оплате:</b> <code>{tariff['kzt']} ₸</code>\n\n"
        "<b>Инструкция:</b>\n"
        f"1. Переведите сумму на номер: <code>{KASPI_NUMBER}</code> ({KASPI_NAME})\n"
        f"2. <b>ОБЯЗАТЕЛЬНО</b> укажите этот код в сообщении к переводу:\n\n"
        f"👉 <code>{unique_code}</code> 👈\n\n"
        "<i>Без этого кода система не сможет найти ваш платеж!</i>\n"
        "После перевода нажмите кнопку ниже."
    )
    
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="✅ Я оплатил", callback_data=f"check_{unique_code}_{devices}"))
    builder.row(types.InlineKeyboardButton(text="« Отмена", callback_data="buy_menu"))
    
    try:
        await callback.message.edit_media(
            media=InputMediaPhoto(media=FSInputFile(photo_path), caption=text, parse_mode="HTML"),
            reply_markup=builder.as_markup()
        )
    except Exception:
        pass
    await callback.answer()

@router.callback_query(F.data.startswith("pay_stars_"))
async def process_pay_stars(callback: types.CallbackQuery, bot: Bot):
    devices = callback.data.split("_")[2]
    tariff = TARIFFS[devices]
    
    invoice_payload = f"stars_{callback.from_user.id}_{devices}_{uuid.uuid4().hex[:8]}"
    prices = [LabeledPrice(label=f"Подписка ({tariff['name']})", amount=tariff['stars'])]
    
    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title="LunarisVPN",
        description=f"Премиум доступ на {tariff['days']} дней ({tariff['name']}).",
        payload=invoice_payload,
        provider_token="", # Для Stars токен пустой
        currency="XTR",
        prices=prices,
        protect_content=True
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pay_rub_"))
async def process_pay_rub(callback: types.CallbackQuery, bot: Bot):
    devices = callback.data.split("_")[2]
    tariff = TARIFFS[devices]
    
    invoice_payload = f"rub_{callback.from_user.id}_{devices}_{uuid.uuid4().hex[:8]}"
    prices = [LabeledPrice(label=f"Подписка ({tariff['name']})", amount=tariff['rub'] * 100)] # Копейки
    
    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title="LunarisVPN",
        description=f"Премиум доступ на {tariff['days']} дней ({tariff['name']}).",
        payload=invoice_payload,
        provider_token=settings.YOOKASSA_TOKEN,
        currency="RUB",
        prices=prices,
        protect_content=True
    )
    await callback.answer()

@router.pre_checkout_query()
async def pre_checkout_handler(pre_checkout_query: PreCheckoutQuery, bot: Bot):
    await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)


@router.message(F.successful_payment)
async def successful_payment_handler(message: types.Message, session: AsyncSession):
    payment_info = message.successful_payment
    payload_parts = payment_info.invoice_payload.split("_")
    
    payment_type = payload_parts[0]
    if payment_type not in ["stars", "rub"]:
        return
        
    user_id = int(payload_parts[1])
    devices = payload_parts[2]
    tariff = TARIFFS[devices]

    new_payment = Payment(
        user_id=user_id,
        amount=payment_info.total_amount,
        currency=payment_info.currency,
        status=PaymentStatus.SUCCESS,
        provider_payment_id=payment_info.telegram_payment_charge_id
    )
    session.add(new_payment)
    

    stmt = select(User).options(selectinload(User.subscription)).where(User.id == user_id)
    user = (await session.execute(stmt)).scalar_one()
    
    now = datetime.now(timezone.utc)
    delta = timedelta(days=tariff['days'])

    if user.subscription:
        user.subscription.end_date = max(user.subscription.end_date, now) + delta
        user.subscription.is_active = True
        user.subscription.device_limit = int(devices)
    else:
        h_uuid = await hiddify_client.create_user(tg_id=user_id, days=tariff['days'])
        
        if not h_uuid:
            await message.answer("⚠️ Оплата прошла, но сервер VPN временно недоступен. Администратор скоро выдаст вам доступ вручную.")
            await session.commit()
            return
            
      
        real_config_link = f"vless://{h_uuid}@141.94.94.242:443?type=tcp&security=reality&pbk=ТВОЙ_PUBLIC_KEY&sni=yahoo.com#LunarisVPN"
            
        new_sub = Subscription(
            user_id=user_id,
            hiddify_uuid=h_uuid,
            link=real_config_link,
            device_limit=int(devices),
            start_date=now,
            end_date=now + delta,
            is_active=True
        )
        session.add(new_sub)

    await session.commit()
    
    photo_path = "assets/lunaris_active.png" 
    
    builder = InlineKeyboardBuilder()
    builder.row(
        types.InlineKeyboardButton(text="🍏 iOS", callback_data="os_ios"),
        types.InlineKeyboardButton(text="🤖 Android", callback_data="os_android")
    )
    builder.row(
        types.InlineKeyboardButton(text="🪟 Windows", callback_data="os_windows"),
        types.InlineKeyboardButton(text="🍎 macOS", callback_data="os_macos")
    )
    
    text = (
        "🌑 <b>L U N A R I S</b> | <i>Доступ открыт</i> ✅\n"
        "━━━━━━━━━━━━━━━━━━━━━\n\n"
        "Транзакция успешно обработана. Ваш персональный сервер запущен.\n\n"
        "1. Выберите вашу операционную систему ниже.\n"
        "2. Скопируйте ключ доступа.\n"
        "3. Установите клиент и нажмите «Добавить конфигурацию».\n\n"
        f"⏳ Срок действия: <b>{tariff['days']} дней</b>."
    )
    
    try:
        await message.answer_photo(
            photo=FSInputFile(photo_path), 
            caption=text, 
            reply_markup=builder.as_markup(), 
            parse_mode="HTML"
        )
    except Exception as e:
        logging.error(f"Media error on success: {e}")
        await message.answer(text, reply_markup=builder.as_markup(), parse_mode="HTML")