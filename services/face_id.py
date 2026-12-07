"""Стабильный «панк»-аватар без своего фото: 48 лиц, номер в БД."""
from __future__ import annotations

from sqlalchemy import text

FACE_COUNT = 48
_ready = False


def pick_face_id(user_id: int) -> int:
    """Один и тот же номер для человека всегда."""
    return abs(int(user_id)) % FACE_COUNT


async def ensure_face_column(session) -> None:
    """Колонка + заполнение пустых номеров. Один раз на процесс."""
    global _ready
    if _ready:
        return
    await session.execute(
        text("ALTER TABLE users ADD COLUMN IF NOT EXISTS face_id SMALLINT")
    )
    await session.execute(
        text(
            """
            UPDATE users
            SET face_id = MOD(ABS(user_id), :n)
            WHERE face_id IS NULL
            """
        ),
        {"n": FACE_COUNT},
    )
    await session.commit()
    _ready = True


async def face_for(session, user_id: int) -> int:
    """Вернуть face_id, при необходимости записать в строку пользователя."""
    await ensure_face_column(session)
    uid = int(user_id)
    value = (
        await session.execute(
            text("SELECT face_id FROM users WHERE user_id = :uid"),
            {"uid": uid},
        )
    ).scalar()
    if value is not None:
        return int(value) % FACE_COUNT
    face = pick_face_id(uid)
    await session.execute(
        text(
            """
            UPDATE users SET face_id = :face
            WHERE user_id = :uid AND face_id IS NULL
            """
        ),
        {"face": face, "uid": uid},
    )
    return face
