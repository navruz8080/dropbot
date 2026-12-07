# database/db.py

import os
import asyncio
import re # Новый импорт для надежного разделения команд
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text

# --------------------------------------------------------
# 📌 Настройки подключения к PostgreSQL
# --------------------------------------------------------

DB_NAME = "dropbot"
DB_USER = "postgres"
DB_PASS = "522663"
DB_HOST = "127.0.0.1"
DB_PORT = "5432"

DATABASE_URL = (
    f"postgresql+asyncpg://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# --------------------------------------------------------
# 📌 Создание Base (нужно для совместимости)
# --------------------------------------------------------

Base = declarative_base()   # ← теперь можно импортировать Base отовсюду

# --------------------------------------------------------
# 📌 Создаём Async Engine и Session
# --------------------------------------------------------

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    future=True,
)

async_session = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# --------------------------------------------------------
# 📌 Путь к schema.sql
# --------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

# --------------------------------------------------------
# 📌 Создание таблиц из schema.sql (ИСПРАВЛЕНО)
# --------------------------------------------------------

def split_sql_commands(sql_script: str) -> list[str]:
    """
    Безопасно разделяет SQL-скрипт на отдельные команды, 
    игнорируя комментарии и сохраняя многострочные команды.
    """
    # 1. Удаляем комментарии (строки, начинающиеся с '--')
    lines = sql_script.splitlines()
    clean_lines = [
        line for line in lines 
        if line.strip() and not line.strip().startswith('--')
    ]
    
    # 2. Объединяем обратно и разделяем по ';', сохраняя пустые строки для фильтрации
    full_clean_script = "\n".join(clean_lines)
    
    # 3. Разделяем по ';', удаляем лишние пробелы и пустые команды
    commands = [
        cmd.strip() 
        for cmd in full_clean_script.split(';') 
        if cmd.strip()
    ]
    return commands


async def init_db():
    """
    Загружает SQL-структуру из schema.sql и создаёт ВСЕ таблицы.
    Запускается 1 раз при старте бота.
    """
    print("📦 Подключение к базе данных PostgreSQL...")

    if not os.path.exists(SCHEMA_PATH):
        raise FileNotFoundError(
            f"❌ Файл schema.sql не найден! Ожидался путь: {SCHEMA_PATH}"
        )

    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    # --- ИСПРАВЛЕНИЕ НАЧАЛО: Разделение команд ---
    commands = split_sql_commands(schema_sql)
    # --- ИСПРАВЛЕНИЕ КОНЕЦ ---

    try:
        async with engine.begin() as conn:
            print("📑 Создание таблиц (если отсутствуют)...")
            
            # ВАЖНО: Выполняем каждую команду отдельно
            for command in commands:
                await conn.execute(text(command)) 
            
            print("✅ Таблицы успешно созданы/обновлены.")
    except SQLAlchemyError as e:
        print("❌ Ошибка при создании таблиц:")
        print(e)
        raise e

# --------------------------------------------------------
# 📌 Получение сессии
# --------------------------------------------------------

async def get_session() -> AsyncSession:
    return async_session()