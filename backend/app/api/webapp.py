import hashlib
import hmac
import json
from urllib.parse import parse_qsl
from fastapi import APIRouter, Depends, HTTPException, Header, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.models import User
from app.core.config import settings
from app.services.hiddify import HiddifyAPIClient

router = APIRouter(prefix="/api/v1/webapp", tags=["Mini App"])
hiddify_client = HiddifyAPIClient(settings.HIDDIFY_BASE_URL, settings.HIDDIFY_ADMIN_SECRET)

# Pydantic модель для входящего запроса от Vue.js
class InitDataPayload(BaseModel):
    initData: str

def validate_telegram_data(init_data: str) -> dict:
    """
    Алгоритм криптографической проверки подписи от Telegram.
    Это Senior-стандарт защиты TMA от спуфинга (подмены данных).
    """
    try:
        parsed_data = dict(parse_qsl(init_data))
        hash_check = parsed_data.pop('hash', None)
        
        if not hash_check:
            raise ValueError("No hash provided")

        # Сортируем ключи в алфавитном порядке (требование Telegram)
        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed_data.items()))
        
        # Генерируем секретный ключ из токена бота
        secret_key = hmac.new(
            key=b"WebAppData", 
            msg=settings.BOT_TOKEN.get_secret_value().encode(), 
            digestmod=hashlib.sha256
        ).digest()
        
        # Вычисляем HMAC-SHA256 подпись
        calculated_hash = hmac.new(
            key=secret_key, 
            msg=data_check_string.encode(), 
            digestmod=hashlib.sha256
        ).hexdigest()

        if calculated_hash != hash_check:
            raise ValueError("Invalid hash signature")
            
        # Если всё ок, парсим JSON с данными юзера
        user_data = json.loads(parsed_data.get('user', '{}'))
        return user_data

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Invalid Telegram initData validation"
        )

# Dependency (Инъекция сессии БД для FastAPI)
async def get_db_session():
    # Предполагается, что sessionmaker импортируется из db.py
    # async with sessionmaker() as session:
    #     yield session
    pass

@router.post("/status")
async def get_dashboard_data(
    payload: InitDataPayload, 
    session: AsyncSession = Depends(get_db_session)
):
    """
    Эндпоинт, который дергает Vue-фронтенд при запуске.
    Возвращает статус подписки, оставшиеся дни и ссылку на подключение.
    """
    # 1. Валидируем подпись. Если хакер подменил данные, функция выбросит ошибку 401
    tg_user = validate_telegram_data(payload.initData)
    user_id = tg_user.get("id")

    if not user_id:
        raise HTTPException(status_code=400, detail="User ID not found in payload")

    # 2. Ищем юзера в базе
    stmt = select(User).options(selectinload(User.subscription)).where(User.id == user_id)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()

    # 3. Формируем ответ для Vue.js
    if not user or not user.subscription or not user.subscription.is_active:
        return {
            "is_active": False,
            "days_left": 0,
            "active_devices": 0,
            "max_devices": 0,
            "vpn_link": None
        }

    sub = user.subscription
    
    # Генерируем deep-link для кнопки "Connect"
    sub_url = hiddify_client.get_subscription_link(sub.hiddify_uuid)
    deep_link = f"hiddify://install-config?url={sub_url}"

    return {
        "is_active": True,
        "days_left": sub.days_left,
        "active_devices": 1, # В Hiddify API v2 сложно получить real-time онлайн девайсов без парсинга логов ядра, пока отдаем заглушку
        "max_devices": sub.device_limit,
        "vpn_link": deep_link
    }