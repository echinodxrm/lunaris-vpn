import httpx
import uuid
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class HiddifyAPIClient:
    """
    Асинхронный клиент для взаимодействия с Hiddify Panel API.
    Реализует паттерн Singleton на уровне инстанса приложения (создается один раз).
    """
    
    def __init__(self, base_url: str, admin_secret: str):
        self.base_url = base_url.rstrip('/')
        self.headers = {
            "Accept": "application/json",
            "Hiddify-API-Key": admin_secret,
            "Content-Type": "application/json"
        }
        # Жесткий таймаут: 5 секунд на соединение, 10 на чтение. 
        # Бот не должен висеть, если сервер недоступен.
        self.timeout = httpx.Timeout(
            connect=5.0, 
            read=10.0, 
            write=10.0, 
            pool=10.0
        )

    async def create_user(self, tg_id: int, days: int = 30) -> Optional[str]:
        """
        Создает пользователя в Hiddify с лимитом в 3 одновременных IP.
        Возвращает UUID пользователя в случае успеха, либо None при ошибке.
        """
        user_uuid = str(uuid.uuid4())
        
        # Payload адаптирован под стандартный Hiddify API
        payload = {
            "uuid": user_uuid,
            "name": f"TG_{tg_id}",
            "usage_limit_GB": 10000,     # Безлимит по трафику (условные 10 ТБ)
            "package_days": days,
            "mode": "no_reset",
            "comment": f"Created via Lunaris Bot for user {tg_id}",
            "enable": True,
            "edgetunnel_ip_limit": 3     # Строгий лимит на 3 одновременных подключения (IP)
        }

        endpoint = f"{self.base_url}/api/v2/admin/user/"

        async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers) as client:
            try:
                response = await client.post(endpoint, json=payload)
                response.raise_for_status()
                
                logger.info(f"User {tg_id} successfully created in Hiddify with UUID {user_uuid}")
                return user_uuid
                
            except httpx.HTTPStatusError as e:
                logger.error(f"Hiddify API HTTP Error: {e.response.status_code} - {e.response.text}")
            except httpx.RequestError as e:
                logger.error(f"Hiddify API Request Error (Server down?): {e}")
            except Exception as e:
                logger.exception(f"Unexpected error in Hiddify client: {e}")
                
            return None

    async def delete_user(self, user_uuid: str) -> bool:
        """
        Удаляет пользователя (при истечении подписки или бане).
        """
        endpoint = f"{self.base_url}/api/v2/admin/user/{user_uuid}/"
        
        async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers) as client:
            try:
                response = await client.delete(endpoint)
                response.raise_for_status()
                return True
            except Exception as e:
                logger.error(f"Failed to delete user {user_uuid}: {e}")
                return False

    def get_subscription_link(self, user_uuid: str) -> str:
        """
        Генерирует базовую ссылку-подписку, которую клиент (iOS/Android/Win/Mac)
        сможет импортировать в один клик.
        """
        # Hiddify использует стандартный роутинг для сабов
        return f"{self.base_url}/{user_uuid}/"