"""Заявки на сотрудничество из профиля Mini App."""
from __future__ import annotations

from typing import Optional

from sqlalchemy import text

from database.db import async_session

KINDS = ("shop", "blog", "pvz")
STATUSES = ("new", "done", "cancelled")


class PartnerOpenError(Exception):
    """У человека уже есть непросмотренная заявка этого типа."""


def clean_message(raw: str) -> str:
    text_value = (raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    return "".join(ch for ch in text_value if ch == "\n" or ch >= " ")


async def ensure_partner_table(session) -> None:
    await session.execute(text(
        """
        CREATE TABLE IF NOT EXISTS partner_requests (
            id SERIAL PRIMARY KEY,
            user_id BIGINT NOT NULL,
            kind VARCHAR(16) NOT NULL,
            message TEXT NOT NULL,
            status VARCHAR(16) NOT NULL DEFAULT 'new',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    ))
    await session.execute(text(
        "CREATE INDEX IF NOT EXISTS idx_partner_requests_status ON partner_requests (status, created_at DESC)"
    ))


async def create_partner_request(user_id: int, kind: str, message: str) -> dict:
    async with async_session() as session:
        await ensure_partner_table(session)
        open_id = (await session.execute(
            text(
                """
                SELECT id FROM partner_requests
                WHERE user_id = :uid AND kind = :kind AND status = 'new'
                LIMIT 1
                """
            ),
            {"uid": user_id, "kind": kind},
        )).scalar()
        if open_id:
            raise PartnerOpenError()
        row = (await session.execute(
            text(
                """
                INSERT INTO partner_requests (user_id, kind, message)
                VALUES (:uid, :kind, :msg)
                RETURNING id
                """
            ),
            {"uid": user_id, "kind": kind, "msg": message},
        )).fetchone()
        await session.commit()
        return {"id": int(row.id)}


async def count_new_partner_requests() -> int:
    async with async_session() as session:
        await ensure_partner_table(session)
        await session.commit()
        total = (await session.execute(
            text("SELECT COUNT(*) FROM partner_requests WHERE status = 'new'")
        )).scalar()
        return int(total or 0)


async def list_partner_requests(status: Optional[str] = None, limit: int = 80) -> list[dict]:
    async with async_session() as session:
        await ensure_partner_table(session)
        await session.commit()
        where = "WHERE p.status = :status" if status else ""
        params = {"lim": limit}
        if status:
            params["status"] = status
        rows = (await session.execute(
            text(
                f"""
                SELECT p.id, p.user_id, p.kind, p.message, p.status, p.created_at,
                       u.full_name, u.phone, u.username, u.user_code
                FROM partner_requests p
                LEFT JOIN users u ON u.user_id = p.user_id
                {where}
                ORDER BY p.created_at DESC
                LIMIT :lim
                """
            ),
            params,
        )).fetchall()
    return [
        {
            "id": int(row.id),
            "user_id": int(row.user_id),
            "kind": row.kind,
            "message": row.message,
            "status": row.status,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "full_name": row.full_name,
            "phone": row.phone,
            "username": row.username,
            "user_code": row.user_code,
        }
        for row in rows
    ]


async def set_partner_status(request_id: int, status: str) -> bool:
    async with async_session() as session:
        await ensure_partner_table(session)
        updated = (await session.execute(
            text(
                """
                UPDATE partner_requests
                SET status = :status
                WHERE id = :id AND status = 'new'
                RETURNING id
                """
            ),
            {"status": status, "id": request_id},
        )).fetchone()
        await session.commit()
        return updated is not None
