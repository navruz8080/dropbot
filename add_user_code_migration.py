"""
Миграция: добавляет колонку user_code в таблицу users.
Запускать один раз: python add_user_code_migration.py
"""
import asyncio
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.db import async_session
from sqlalchemy import text


async def migrate():
    async with async_session() as session:
        # Проверяем, существует ли колонка уже
        check = await session.execute(text("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name='users' AND column_name='user_code'
        """))
        if check.fetchone():
            print("OK: column user_code already exists — nothing to do.")
            return

        # Добавляем колонку
        await session.execute(text("""
            ALTER TABLE users
            ADD COLUMN user_code VARCHAR(24) UNIQUE DEFAULT NULL
        """))
        await session.commit()
        print("OK: column user_code added to users table.")
        print("   Old users: user_code = NULL (legacy address format).")
        print("   New users: code is generated upon registration.")


if __name__ == "__main__":
    asyncio.run(migrate())
