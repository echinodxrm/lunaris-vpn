from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr, PostgresDsn, field_validator
from typing import List, Any

class Settings(BaseSettings):
    """
    Главный класс конфигурации приложения.
    Pydantic автоматически читает переменные из .env файла и валидирует их типы.
    """


    @field_validator("ADMIN_IDS", mode="before")
    @classmethod
    def parse_admin_ids(cls, v: Any) -> List[int]:
        if isinstance(v, str):
            # Если пришла строка "123,456", убираем лишнее и делим по запятой
            return [int(x.strip()) for x in v.split(",") if x.strip()]
        return v
    
    # === TELEGRAM BOT ===
    # Токен бота (используем SecretStr для защиты от случайного вывода в логи)
    BOT_TOKEN: SecretStr
    
    # Список Telegram ID администраторов (парсится из строки вида "123456,987654")
    ADMIN_IDS: List[int] = [8391913543]

    # === DATABASE ===
    # Строка подключения к PostgreSQL (Pydantic сам проверит правильность формата URI)
    POSTGRES_URI: str

    # === HIDDIFY VPN CORE ===
    # URL панели Hiddify (без слеша на конце)
    HIDDIFY_BASE_URL: str
    
    # API ключ администратора из настроек Hiddify
    HIDDIFY_ADMIN_SECRET: SecretStr

    # === PAYMENTS ===
    # Токен провайдера ЮKassa / Robokassa (выдается в BotFather)
    YOOKASSA_TOKEN: str = ""

    # Настройки загрузки из файла .env
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore" # Игнорировать переменные в .env, которых нет в этом классе
    )

# Создаем синглтон настроек, который будет импортироваться во все остальные файлы
settings = Settings()