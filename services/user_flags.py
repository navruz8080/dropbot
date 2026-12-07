from sqlalchemy import text

from database.db import async_session


async def _ensure_user_flags_table() -> None:
    async with async_session() as session:
        await session.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS user_flags (
                    user_id BIGINT NOT NULL,
                    flag_key VARCHAR(120) NOT NULL,
                    flag_value BOOLEAN DEFAULT TRUE,
                    updated_at TIMESTAMP DEFAULT NOW(),
                    PRIMARY KEY (user_id, flag_key)
                )
                """
            )
        )
        await session.commit()


async def get_user_flag(user_id: int, flag_key: str) -> bool:
    await _ensure_user_flags_table()
    async with async_session() as session:
        result = await session.execute(
            text(
                """
                SELECT flag_value
                FROM user_flags
                WHERE user_id = :uid AND flag_key = :key
                """
            ),
            {"uid": user_id, "key": flag_key},
        )
        value = result.scalar_one_or_none()
        return bool(value) if value is not None else False


async def set_user_flag(user_id: int, flag_key: str, value: bool = True) -> None:
    await _ensure_user_flags_table()
    async with async_session() as session:
        await session.execute(
            text(
                """
                INSERT INTO user_flags (user_id, flag_key, flag_value, updated_at)
                VALUES (:uid, :key, :val, NOW())
                ON CONFLICT (user_id, flag_key)
                DO UPDATE SET flag_value = EXCLUDED.flag_value, updated_at = NOW()
                """
            ),
            {"uid": user_id, "key": flag_key, "val": value},
        )
        await session.commit()

