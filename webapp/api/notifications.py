"""Личные уведомления Mini App."""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import bindparam, text

from database.db import async_session
from services.inbox import ensure_inbox, payload_dict
from services.track_facts import facts_from_row, merge_track
from webapp.auth import TelegramUser, get_current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])


class NoteItem(BaseModel):
    id: int
    kind: str
    payload: dict
    created_at: datetime
    read_at: Optional[datetime] = None


def _item(row, facts: dict | None = None) -> NoteItem:
    payload = dict(payload_dict(row.payload))
    if facts is not None:
        tracks = []
        for raw in payload.get("tracks") or []:
            if not isinstance(raw, dict):
                continue
            extra = None
            try:
                extra = facts.get(int(raw.get("id")))
            except (TypeError, ValueError):
                extra = None
            tracks.append(merge_track(raw, extra))
        payload["tracks"] = tracks
    return NoteItem(
        id=int(row.id),
        kind=str(row.kind),
        payload=payload,
        created_at=row.created_at,
        read_at=row.read_at,
    )


async def _package_facts(session, user_id: int, rows) -> dict:
    ids = []
    for row in rows:
        for raw in (payload_dict(row.payload).get("tracks") or []):
            if not isinstance(raw, dict):
                continue
            try:
                ids.append(int(raw.get("id")))
            except (TypeError, ValueError):
                continue
    unique = list(dict.fromkeys(ids))
    if not unique:
        return {}
    stmt = text(
        """
        SELECT p.id,
               p.track_number,
               p.description,
               p.custom_label,
               p.weight,
               p.status,
               p.updated_at,
               pvz.name AS pvz_name,
               (
                 SELECT MIN(h.timestamp)
                 FROM package_history h
                 WHERE h.package_id = p.id
                   AND UPPER(TRIM(h.status)) IN ('IU_STOCK', 'IN_STOCK')
               ) AS accepted_at
        FROM packages p
        LEFT JOIN pvz ON pvz.id = p.pvz_id
        WHERE p.user_id = :uid
          AND p.id IN :ids
        """
    ).bindparams(bindparam("ids", expanding=True))
    found = (
        await session.execute(stmt, {"uid": user_id, "ids": unique})
    ).fetchall()
    return {int(row.id): facts_from_row(row) for row in found}


@router.get("/summary")
async def summary(user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        await ensure_inbox(session)
        await session.commit()
        unread = (
            await session.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM user_notifications
                    WHERE user_id = :uid
                      AND read_at IS NULL
                      AND created_at >= NOW() - INTERVAL '30 days'
                    """
                ),
                {"uid": int(user.id)},
            )
        ).scalar()
    return {"unread": int(unread or 0)}


@router.get("")
async def listing(user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        await ensure_inbox(session)
        await session.commit()
        rows = (
            await session.execute(
                text(
                    """
                    SELECT id, kind, payload, created_at, read_at
                    FROM user_notifications
                    WHERE user_id = :uid
                      AND created_at >= NOW() - INTERVAL '30 days'
                    ORDER BY created_at DESC
                    LIMIT 40
                    """
                ),
                {"uid": int(user.id)},
            )
        ).fetchall()
        unread = sum(1 for row in rows if row.read_at is None)
        facts = await _package_facts(session, int(user.id), rows)
    return {"unread": unread, "items": [_item(row, facts) for row in rows]}


@router.get("/{note_id:int}")
async def one(note_id: int, user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        await ensure_inbox(session)
        await session.commit()
        row = (
            await session.execute(
                text(
                    """
                    SELECT id, kind, payload, created_at, read_at
                    FROM user_notifications
                    WHERE id = :id AND user_id = :uid
                    """
                ),
                {"id": note_id, "uid": int(user.id)},
            )
        ).fetchone()
        facts = await _package_facts(session, int(user.id), [row] if row else [])
    if not row:
        raise HTTPException(status_code=404, detail="Уведомление не найдено")
    return _item(row, facts)


@router.post("/{note_id:int}/read")
async def mark_read(note_id: int, user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        await ensure_inbox(session)
        await session.execute(
            text(
                """
                UPDATE user_notifications
                SET read_at = NOW()
                WHERE id = :id AND user_id = :uid AND read_at IS NULL
                """
            ),
            {"id": note_id, "uid": int(user.id)},
        )
        unread = (
            await session.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM user_notifications
                    WHERE user_id = :uid
                      AND read_at IS NULL
                      AND created_at >= NOW() - INTERVAL '30 days'
                    """
                ),
                {"uid": int(user.id)},
            )
        ).scalar()
        await session.commit()
    return {"ok": True, "unread": int(unread or 0)}
