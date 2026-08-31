import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

# Импортируем наши настройки и главную метадату (Base), 
# чтобы Alembic "увидел" таблицы Users, Subscriptions, Payments
from app.core.config import settings
from app.db.models import Base

# Инициализация логгера из alembic.ini
config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Указываем целевую метадату для автогенерации
target_metadata = Base.metadata

def do_run_migrations(connection: Connection) -> None:
    """Синхронная обертка для выполнения миграций."""
    context.configure(
        connection=connection, 
        target_metadata=target_metadata,
        compare_type=True, # Важно: отслеживать изменения типов данных (например, String(50) -> String(255))
    )
    with context.begin_transaction():
        context.run_migrations()

async def run_async_migrations() -> None:
    """Асинхронное подключение к базе и запуск процесса."""
    # Динамически подтягиваем URI базы из нашего .env
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = str(settings.POSTGRES_URI)

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()

def run_migrations_online() -> None:
    """Точка входа (запускается при команде alembic upgrade head)."""
    asyncio.run(run_async_migrations())

# Запускаем онлайн-режим (оффлайн режим в асинхронном SQLAlchemy используется крайне редко)
run_migrations_online()