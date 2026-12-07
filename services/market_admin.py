"""CRUD для модерации маркета в админ-панели Telegram."""

from __future__ import annotations

import json
import os
from typing import Any, Optional

from sqlalchemy import text

from database.db import async_session

MEDIA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "webapp",
    "media",
    "market",
)

CATEGORY_LABELS = {
    "electronics": "Электроника",
    "clothes": "Одежда и обувь",
    "home": "Для дома",
    "kids": "Детям",
    "beauty": "Красота и здоровье",
    "auto": "Авто",
    "other": "Другое",
}


def category_label(key: str | None) -> str:
    if not key:
        return CATEGORY_LABELS["other"]
    return CATEGORY_LABELS.get(key, key)


async def list_pending_market_listings(limit: int = 20) -> list[dict[str, Any]]:
    async with async_session() as session:
        rows = await session.execute(
            text("""
                SELECT m.id, m.title, m.price, m.currency, m.status, m.photos,
                       m.created_at, m.description, m.category,
                       COALESCE(u.full_name, u.username, CAST(m.user_id AS TEXT)) AS seller_name,
                       m.user_id
                FROM market_listings m
                LEFT JOIN users u ON u.user_id = m.user_id
                WHERE m.status = 'pending'
                ORDER BY m.created_at ASC
                LIMIT :lim
            """),
            {"lim": limit},
        )
        return [dict(r._mapping) for r in rows.fetchall()]


async def get_market_listing(listing_id: int) -> Optional[dict[str, Any]]:
    async with async_session() as session:
        row = await session.execute(
            text("""
                SELECT m.*, COALESCE(u.full_name, u.username) AS seller_name
                FROM market_listings m
                LEFT JOIN users u ON u.user_id = m.user_id
                WHERE m.id = :id
            """),
            {"id": listing_id},
        )
        r = row.fetchone()
        return dict(r._mapping) if r else None


async def set_market_listing_status(
    listing_id: int, status: str, *, reason: Optional[str] = None
) -> Optional[dict[str, Any]]:
    async with async_session() as session:
        row = await session.execute(
            text("""
                UPDATE market_listings
                SET status = :status,
                    reject_reason = :reason,
                    updated_at = NOW()
                WHERE id = :id
                RETURNING user_id, title
            """),
            {"id": listing_id, "status": status, "reason": reason},
        )
        r = row.fetchone()
        await session.commit()
        return dict(r._mapping) if r else None


def first_photo_path(listing: dict[str, Any]) -> Optional[str]:
    try:
        photos = json.loads(listing.get("photos") or "[]")
    except (TypeError, ValueError):
        photos = []
    if not photos:
        return None
    name = os.path.basename(str(photos[0]))
    path = os.path.join(MEDIA_DIR, name)
    return path if os.path.exists(path) else None
