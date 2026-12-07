"""Заходы в бот и Mini App — для волны по часам в админке (Душанбе)."""
from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from database.db import async_session

logger = logging.getLogger(__name__)

# Тестовый пользователь Mini App без initData.
_SKIP_USER_IDS = {123456789}
_READY = False


async def _create_table(session: AsyncSession) -> None:
    await session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS user_visits (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                source VARCHAR(20) NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
    )
    await session.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS idx_user_visits_created
            ON user_visits (created_at DESC)
            """
        )
    )
    await session.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS idx_user_visits_user_created
            ON user_visits (user_id, created_at DESC)
            """
        )
    )


async def ensure_user_visits_table(session: AsyncSession | None = None) -> None:
    global _READY
    if session is not None:
        await _create_table(session)
        _READY = True
        return
    async with async_session() as own:
        await _create_table(own)
        await own.commit()
        _READY = True


async def record_visit(user_id: int | None, source: str) -> None:
    """Пишем заход, если с прошлого такого же прошло больше 15 минут."""
    try:
        uid = int(user_id or 0)
    except (TypeError, ValueError):
        return
    if uid <= 0 or uid in _SKIP_USER_IDS:
        return
    src = "miniapp" if source == "miniapp" else "bot"
    try:
        async with async_session() as session:
            if not _READY:
                await ensure_user_visits_table(session)
            await session.execute(
                text(
                    """
                    INSERT INTO user_visits (user_id, source, created_at)
                    SELECT CAST(:uid AS BIGINT), CAST(:src AS VARCHAR(20)), NOW()
                    WHERE NOT EXISTS (
                        SELECT 1 FROM user_visits
                        WHERE user_id = CAST(:uid AS BIGINT)
                          AND source = CAST(:src AS VARCHAR(20))
                          AND created_at > NOW() - INTERVAL '15 minutes'
                    )
                    """
                ),
                {"uid": uid, "src": src},
            )
            await session.commit()
    except Exception:
        logger.exception("record_visit failed")
