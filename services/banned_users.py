"""Блок повторной регистрации. Запись живёт отдельно от users."""
from __future__ import annotations

from sqlalchemy import text

from database.db import async_session

BAN_MESSAGE = "Доступ к Drop закрыт. Регистрация для этого аккаунта недоступна."


def normalize_phone(phone: str | None) -> str:
    return "".join(ch for ch in (phone or "") if ch.isdigit())


async def ensure_banned_users_table() -> None:
    async with async_session() as session:
        await session.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS banned_users (
                    user_id BIGINT PRIMARY KEY,
                    user_code VARCHAR(24),
                    phone VARCHAR(40),
                    reason TEXT,
                    banned_at TIMESTAMP DEFAULT NOW()
                )
                """
            )
        )
        await session.execute(
            text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS banned_users_phone_idx
                ON banned_users (phone)
                WHERE phone IS NOT NULL AND phone <> ''
                """
            )
        )
        await session.commit()


async def is_user_banned(user_id: int) -> bool:
    await ensure_banned_users_table()
    async with async_session() as session:
        row = (
            await session.execute(
                text("SELECT 1 FROM banned_users WHERE user_id = :uid"),
                {"uid": int(user_id)},
            )
        ).first()
    return row is not None


async def is_phone_banned(phone: str | None) -> bool:
    digits = normalize_phone(phone)
    if len(digits) < 7:
        return False
    await ensure_banned_users_table()
    async with async_session() as session:
        row = (
            await session.execute(
                text("SELECT 1 FROM banned_users WHERE phone = :phone"),
                {"phone": digits},
            )
        ).first()
    return row is not None
