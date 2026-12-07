"""Живой статус двери ПВЗ: открыто / отошёл / обед / закрыто.

Отошёл и обед сами становятся «открыто», когда вышло presence_until.
Закрыто держится, пока оператор не нажмёт «Открыто».
Часы на экране — Душанбе; в базе момент хранится как timestamptz.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import text as sql_text

from database.db import async_session
from services.admin_access import grant_bot_admin

logger = logging.getLogger(__name__)

DOOR_MINUTES = (15, 30, 45, 60)

# Назначенные операторы двери. Уже есть в списке админов.
# Спитамен — 860380248, Худжанд — 8776557155.
DOOR_OPERATORS = (
    {"telegram_id": 860380248, "code_prefix": "SP", "username": "Azflash25"},
    {"telegram_id": 8776557155, "code_prefix": "KH19", "username": "ernazarzade"},
)

# Видят и меняют дверь обоих офисов. В pvz_operators их нет.
DOOR_SUPER_ADMINS = (317295540, 7924880118)

OFFICE_LABELS = {
    "SP": "Офис Спитамен",
    "KH19": "Офис 19 мкр",
}

_READY = False
_LOCK = asyncio.Lock()


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def effective_presence(presence, until, now: datetime) -> tuple[str, Optional[datetime]]:
    """Статус, который видит клиент. Просроченный отход и обед — это уже открыто."""
    status = (presence or "open").strip().lower()
    if status not in {"open", "away", "lunch", "closed"}:
        status = "open"
    if status in {"away", "lunch"}:
        end = _as_utc(until) if until is not None else None
        if end is None or end <= _as_utc(now):
            return "open", None
        return status, end
    if status == "closed":
        return "closed", None
    return "open", None


def plan_presence(presence: str, minutes: Optional[int], now: datetime) -> tuple[str, Optional[datetime]]:
    """Что записать в базу. Обед без минут — час. Закрыто без таймера."""
    status = (presence or "").strip().lower()
    if status == "open":
        return "open", None
    if status == "closed":
        return "closed", None
    if status not in {"away", "lunch"}:
        raise ValueError("Неизвестный статус")
    chosen = minutes
    if chosen is None and status == "lunch":
        chosen = 60
    if chosen not in DOOR_MINUTES:
        raise ValueError("Выберите 15, 30, 45 или 60 минут")
    return status, _as_utc(now) + timedelta(minutes=int(chosen))


def office_label(code_prefix, fallback: Optional[str] = None) -> str:
    key = (code_prefix or "").strip().upper()
    if key in OFFICE_LABELS:
        return OFFICE_LABELS[key]
    return (fallback or "").strip() or "ПВЗ"


def door_payload(
    presence,
    until,
    username,
    telegram_id,
    now: Optional[datetime] = None,
    code_prefix=None,
    place_name: Optional[str] = None,
) -> dict:
    moment = now or datetime.now(timezone.utc)
    status, end = effective_presence(presence, until, moment)
    contact_id = int(telegram_id) if telegram_id else None
    name = (username or "").strip().lstrip("@") or None
    return {
        "presence": status,
        "until": end.isoformat() if end else None,
        "contact_username": name,
        "contact_telegram_id": contact_id,
        "name": office_label(code_prefix, place_name),
    }


async def _ddl(session) -> None:
    statements = (
        "ALTER TABLE pvz ADD COLUMN IF NOT EXISTS presence VARCHAR(16) NOT NULL DEFAULT 'open'",
        "ALTER TABLE pvz ADD COLUMN IF NOT EXISTS presence_until TIMESTAMPTZ",
        "ALTER TABLE pvz ADD COLUMN IF NOT EXISTS presence_updated_by BIGINT",
        "ALTER TABLE pvz ADD COLUMN IF NOT EXISTS presence_updated_at TIMESTAMPTZ",
        "ALTER TABLE pvz ADD COLUMN IF NOT EXISTS contact_telegram_id BIGINT",
        "ALTER TABLE pvz ADD COLUMN IF NOT EXISTS contact_username VARCHAR(64)",
        """
        CREATE TABLE IF NOT EXISTS pvz_operators (
            telegram_id BIGINT NOT NULL,
            pvz_id INTEGER NOT NULL REFERENCES pvz(id),
            PRIMARY KEY (telegram_id, pvz_id)
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_pvz_operators_telegram
        ON pvz_operators (telegram_id)
        """,
    )
    for statement in statements:
        await session.execute(sql_text(statement))


async def _seed_operators(session) -> None:
    for uid in DOOR_SUPER_ADMINS:
        grant_bot_admin(uid)
        await session.execute(
            sql_text("DELETE FROM pvz_operators WHERE telegram_id = :tid"),
            {"tid": int(uid)},
        )
    for op in DOOR_OPERATORS:
        grant_bot_admin(op["telegram_id"])
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT id FROM pvz
                    WHERE UPPER(COALESCE(code_prefix, '')) = :prefix
                      AND COALESCE(is_active, TRUE)
                    ORDER BY id
                    LIMIT 1
                    """
                ),
                {"prefix": op["code_prefix"]},
            )
        ).first()
        if not row:
            logger.warning("pvz door: no active pvz for prefix %s", op["code_prefix"])
            continue
        pvz_id = int(row[0])
        await session.execute(
            sql_text(
                """
                INSERT INTO pvz_operators (telegram_id, pvz_id)
                VALUES (:tid, :pvz)
                ON CONFLICT (telegram_id, pvz_id) DO NOTHING
                """
            ),
            {"tid": op["telegram_id"], "pvz": pvz_id},
        )
        live = (
            await session.execute(
                sql_text("SELECT username FROM users WHERE user_id = :tid"),
                {"tid": op["telegram_id"]},
            )
        ).scalar()
        username = (live or op["username"] or "").strip().lstrip("@") or None
        await session.execute(
            sql_text(
                """
                UPDATE pvz
                SET contact_telegram_id = :tid,
                    contact_username = :username
                WHERE id = :pvz
                """
            ),
            {"tid": op["telegram_id"], "username": username, "pvz": pvz_id},
        )


async def ensure_pvz_presence() -> None:
    global _READY
    if _READY:
        return
    async with _LOCK:
        if _READY:
            return
        async with async_session() as session:
            await _ddl(session)
            await _seed_operators(session)
            await session.commit()
        _READY = True


def _row_door(row, now: datetime) -> dict:
    payload = door_payload(
        row.presence,
        row.presence_until,
        row.contact_username,
        row.contact_telegram_id,
        now,
        code_prefix=getattr(row, "code_prefix", None),
        place_name=row.name,
    )
    return {
        "id": int(row.id),
        "code_prefix": getattr(row, "code_prefix", None),
        "city": getattr(row, "city", None),
        **payload,
    }


_DOOR_COLUMNS = """
    id, name, code_prefix, city,
    presence, presence_until,
    contact_telegram_id, contact_username
"""

_DOOR_SQL = f"""
    SELECT {_DOOR_COLUMNS}
    FROM pvz
    WHERE COALESCE(is_active, TRUE)
    ORDER BY id
"""

_ONE_SQL = f"""
    SELECT {_DOOR_COLUMNS}
    FROM pvz
    WHERE id = :id
"""


async def _allowed_ids(session, telegram_id: int) -> Optional[set[int]]:
    """None — админ без привязки, видит все ПВЗ. Иначе только свои."""
    rows = (
        await session.execute(
            sql_text("SELECT pvz_id FROM pvz_operators WHERE telegram_id = :tid"),
            {"tid": int(telegram_id)},
        )
    ).fetchall()
    if not rows:
        return None
    return {int(r[0]) for r in rows}


async def list_doors(telegram_id: int) -> list[dict]:
    await ensure_pvz_presence()
    now = datetime.now(timezone.utc)
    async with async_session() as session:
        allowed = await _allowed_ids(session, telegram_id)
        rows = (await session.execute(sql_text(_DOOR_SQL))).fetchall()
    doors = []
    for row in rows:
        if allowed is not None and int(row.id) not in allowed:
            continue
        doors.append(_row_door(row, now))
    return doors


async def set_door(telegram_id: int, pvz_id: int, presence: str, minutes: Optional[int]) -> dict:
    await ensure_pvz_presence()
    try:
        status, until = plan_presence(presence, minutes, datetime.now(timezone.utc))
    except ValueError as exc:
        return {"ok": False, "error": "bad", "message": str(exc)}

    async with async_session() as session:
        allowed = await _allowed_ids(session, telegram_id)
        if allowed is not None and int(pvz_id) not in allowed:
            return {"ok": False, "error": "forbidden", "message": "Этот ПВЗ вам не назначен"}
        exists = (
            await session.execute(
                sql_text(
                    "SELECT id FROM pvz WHERE id = :id AND COALESCE(is_active, TRUE)"
                ),
                {"id": int(pvz_id)},
            )
        ).first()
        if not exists:
            return {"ok": False, "error": "not_found", "message": "ПВЗ не найден"}
        await session.execute(
            sql_text(
                """
                UPDATE pvz
                SET presence = :presence,
                    presence_until = :until,
                    presence_updated_by = :uid,
                    presence_updated_at = NOW()
                WHERE id = :id
                """
            ),
            {
                "presence": status,
                "until": until,
                "uid": int(telegram_id),
                "id": int(pvz_id),
            },
        )
        await session.commit()
        row = (
            await session.execute(sql_text(_ONE_SQL), {"id": int(pvz_id)})
        ).first()
    if not row:
        return {"ok": False, "error": "not_found", "message": "ПВЗ не найден"}
    return {"ok": True, "door": _row_door(row, datetime.now(timezone.utc))}
