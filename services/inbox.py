"""Личная лента Mini App: строка в базе и короткий пинг в бот."""
from __future__ import annotations

import json
import os
from typing import Any

from sqlalchemy import text

from services.inbox_text import OPEN_LABEL, bot_message, norm_lang, should_ping
from services.tg_http import tg_send_message

MINI_APP_URL = (os.getenv("MINI_APP_URL") or "https://app.dropwork.work").rstrip("/")


def notifications_url() -> str:
    return f"{MINI_APP_URL}/notifications"


def ping_markup(lang: str | None) -> dict:
    label = OPEN_LABEL[norm_lang(lang)]
    return {
        "inline_keyboard": [[{
            "text": label,
            "web_app": {"url": notifications_url()},
        }]]
    }


async def ensure_inbox(session) -> None:
    await session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS user_notifications (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                kind VARCHAR(32) NOT NULL,
                payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                read_at TIMESTAMPTZ
            )
            """
        )
    )
    await session.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS idx_user_notifications_user_created
            ON user_notifications (user_id, created_at DESC)
            """
        )
    )
    await session.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS idx_user_notifications_unread
            ON user_notifications (user_id)
            WHERE read_at IS NULL
            """
        )
    )


async def count_unread(session, user_id: int) -> int:
    value = (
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
            {"uid": int(user_id)},
        )
    ).scalar()
    return int(value or 0)


async def insert_note(session, user_id: int, kind: str, payload: dict) -> None:
    await session.execute(
        text(
            """
            INSERT INTO user_notifications (user_id, kind, payload)
            VALUES (:uid, :kind, CAST(:payload AS jsonb))
            """
        ),
        {
            "uid": int(user_id),
            "kind": kind,
            "payload": json.dumps(payload or {}, ensure_ascii=False),
        },
    )


async def ping_http(chat_id: int, lang: str | None, unread: int, ready_count: int = 0) -> bool:
    return await tg_send_message(
        int(chat_id),
        bot_message(lang, unread, ready_count),
        reply_markup=ping_markup(lang),
    )


async def ping_bot(bot, chat_id: int, lang: str | None, unread: int, ready_count: int = 0) -> bool:
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

    from services.telegram_safe import safe_send_message

    label = OPEN_LABEL[norm_lang(lang)]
    markup = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text=label, web_app=WebAppInfo(url=notifications_url())),
        ]]
    )
    return await safe_send_message(
        bot=bot,
        chat_id=int(chat_id),
        text=bot_message(lang, unread, ready_count),
        reply_markup=markup,
    )


async def deliver_note(
    user_id: int,
    kind: str,
    payload: dict,
    *,
    ready_count: int = 0,
) -> None:
    """Одна строка вне цикла посылок: маркет, доп. услуга."""
    from database.db import async_session
    from services.users import get_user_language

    uid = int(user_id)
    async with async_session() as session:
        await ensure_inbox(session)
        before = await count_unread(session, uid)
        await insert_note(session, uid, kind, payload)
        await session.commit()
    if not should_ping(before, ready_count > 0):
        return
    lang = await get_user_language(uid)
    await ping_http(uid, lang, before + 1, ready_count)


async def market_near_candidates(session) -> list[dict[str, Any]]:
    """Новые чужие объявления в городе человека. Не чаще раза в сутки."""
    rows = (
        await session.execute(
            text(
                """
                WITH day_start AS (
                    SELECT (
                        date_trunc('day', NOW() AT TIME ZONE 'Asia/Dushanbe')
                        AT TIME ZONE 'Asia/Dushanbe'
                    ) AS ts
                ),
                people AS (
                    SELECT
                        u.user_id,
                        CASE
                            WHEN REPLACE(UPPER(COALESCE(u.user_code, '')), ' ', '') LIKE 'KH%'
                                THEN 'khujand'
                            WHEN REPLACE(UPPER(COALESCE(u.user_code, '')), ' ', '') LIKE 'SP%'
                                THEN 'spitamen'
                        END AS city
                    FROM users u
                ),
                fresh AS (
                    SELECT m.city, m.user_id AS seller_id, COUNT(*) AS n
                    FROM market_listings m
                    CROSS JOIN day_start d
                    WHERE m.status = 'approved'
                      AND m.city IN ('khujand', 'spitamen')
                      AND COALESCE(m.updated_at, m.created_at) >= d.ts
                    GROUP BY m.city, m.user_id
                )
                SELECT p.user_id, p.city, SUM(f.n) AS n
                FROM people p
                JOIN fresh f ON f.city = p.city AND f.seller_id <> p.user_id
                CROSS JOIN day_start d
                WHERE p.city IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1
                      FROM user_notifications note
                      WHERE note.user_id = p.user_id
                        AND note.kind = 'market_near'
                        AND note.created_at >= d.ts
                  )
                GROUP BY p.user_id, p.city
                HAVING SUM(f.n) > 0
                LIMIT 200
                """
            )
        )
    ).fetchall()
    found = []
    for row in rows:
        found.append({
            "user_id": int(row.user_id),
            "city": str(row.city),
            "count": int(row.n),
        })
    return found


def payload_dict(raw: Any) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw:
        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return loaded if isinstance(loaded, dict) else {}
    return {}
