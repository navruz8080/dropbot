"""Карточка «подпишитесь»: соцсети и чат пункта выдачи.

Суббота, 09:00 по Душанбе, один раз, всем клиентам.
"""
from __future__ import annotations

import asyncio
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import text as sql_text

from database.db import async_session
from services import parcel_widget
from services.links_widget_html import links_html
from services.links_widget_text import links_caption, links_ui
from services.parcel_widget import (
    CAPTION_LIMIT,
    UNREACHABLE,
    chat_language,
    is_unreachable,
    post_widget_body,
    widgets_blocked,
)
from services.parcel_widget_html import html_fits

__all__ = [
    "INSTAGRAM_URL",
    "NOT_PILOT",
    "SITE_URL",
    "TIKTOK_URL",
    "SEND_HOUR",
    "SEND_WEEKDAY",
    "links_request",
    "pvz_chat_url",
    "run_links_widget_wave",
    "send_links_notice",
    "start_links_widget_loop",
    "wants_links_card",
]

NOT_PILOT = "not pilot"
SEND_HOUR = 9  # Asia/Dushanbe
SEND_WEEKDAY = 5  # суббота
_TZ = ZoneInfo("Asia/Dushanbe")
_GAP_SECONDS = 0.05
# Официальные https: виджет открывает их через openLink, и система поднимает приложение.
TIKTOK_URL = "https://www.tiktok.com/@droptjk"
INSTAGRAM_URL = "https://www.instagram.com/droptjk"
SITE_URL = "https://www.dropwork.work"
_USERNAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{3,31}")


def wants_links_card(chat_id: int | None) -> bool:
    """Утреннюю карточку шлём любому клиенту с валидным chat_id."""
    try:
        return int(chat_id or 0) > 0
    except (TypeError, ValueError):
        return False


def pvz_chat_url(username: str | None) -> str | None:
    """https://t.me/имя. Числовой id виджету не открыть: tg: он не принимает."""
    name = str(username or "").strip().lstrip("@")
    if not _USERNAME.fullmatch(name):
        return None
    return f"https://t.me/{name}"


async def user_pvz_chat(user_id: int) -> str | None:
    try:
        async with async_session() as session:
            username = (
                await session.execute(
                    sql_text(
                        """
                        SELECT p.contact_username
                        FROM users u
                        LEFT JOIN pvz p ON p.id = u.pvz_id
                        WHERE u.user_id = :uid
                        """
                    ),
                    {"uid": int(user_id)},
                )
            ).scalar()
    except Exception as error:
        print(f"❌ Чат ПВЗ для {user_id}: {type(error).__name__}")
        return None
    return pvz_chat_url(username)


def links_request(
    chat_id: int,
    lang: str | None = "ru",
    pvz_url: str | None = None,
    with_caption: bool | None = None,
) -> dict | None:
    html = links_html(TIKTOK_URL, INSTAGRAM_URL, SITE_URL, pvz_url or "", lang)
    if not html_fits(html):
        return None
    body = {"chat_id": int(chat_id), "html": html, "width": 0, "height": 0}
    if parcel_widget.SEND_CAPTION if with_caption is None else with_caption:
        body["caption"] = links_caption(lang)[:CAPTION_LIMIT]
    return body


def _text_keyboard(lang: str | None, pvz_url: str | None) -> dict:
    words = links_ui(lang)
    rows = [
        [{"text": words["tiktok"], "url": TIKTOK_URL}],
        [{"text": words["instagram"], "url": INSTAGRAM_URL}],
        [{"text": words["site"], "url": SITE_URL}],
    ]
    if pvz_url:
        rows.append([{"text": words["support"], "url": pvz_url}])
    return {"inline_keyboard": rows}


async def send_links_notice(chat_id: int, *, fallback: bool = True) -> tuple[bool, str]:
    """Карточка соцсетей. Кнопка ПВЗ есть, только если у пункта есть @username.

    fallback=False оставляет отказ Telegram как есть, без текста с кнопками.
    """
    from services.tg_http import tg_send_message

    if not wants_links_card(chat_id):
        return False, NOT_PILOT
    target = int(chat_id)
    lang = await chat_language(target)
    pvz_url = await user_pvz_chat(target)
    ok, error = await post_widget_body(links_request(target, lang, pvz_url))
    if ok:
        return True, "widget"
    if is_unreachable(error):
        return False, UNREACHABLE
    if not fallback:
        print(f"❌ Карточка ссылок для {target} не ушла ({error})")
        return False, error or "send failed"
    print(f"❌ Карточка ссылок для {target} не ушла ({error}), шлём текстом")
    if await tg_send_message(target, links_caption(lang), _text_keyboard(lang, pvz_url)):
        return True, "text"
    return False, error or "send failed"


async def _ensure_log_table(session) -> None:
    await session.execute(
        sql_text(
            """
            CREATE TABLE IF NOT EXISTS links_widget_log (
                user_id BIGINT NOT NULL,
                day DATE NOT NULL,
                sent_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                PRIMARY KEY (user_id, day)
            )
            """
        )
    )


async def _client_ids(session) -> list[int]:
    rows = (
        await session.execute(
            sql_text(
                """
                SELECT user_id FROM users
                WHERE COALESCE(user_id, 0) > 0
                ORDER BY user_id
                """
            )
        )
    ).fetchall()
    return [int(row[0]) for row in rows]


async def _already_sent(session, user_id: int, day) -> bool:
    row = (
        await session.execute(
            sql_text(
                """
                SELECT 1 FROM links_widget_log
                WHERE user_id = :uid AND day = :day
                """
            ),
            {"uid": int(user_id), "day": day},
        )
    ).first()
    return row is not None


async def _mark_sent(session, user_id: int, day) -> None:
    await session.execute(
        sql_text(
            """
            INSERT INTO links_widget_log (user_id, day, sent_at)
            VALUES (:uid, :day, NOW())
            ON CONFLICT (user_id, day) DO NOTHING
            """
        ),
        {"uid": int(user_id), "day": day},
    )


async def run_links_widget_wave(now: datetime | None = None) -> dict:
    """В субботу после 09:00 по Душанбе — одна карточка «подпишитесь» каждому клиенту."""
    moment = now or datetime.now(_TZ)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=_TZ)
    else:
        moment = moment.astimezone(_TZ)
    if moment.weekday() != SEND_WEEKDAY:
        return {"skipped": "not_saturday", "sent": 0, "failed": 0}
    if moment.hour < SEND_HOUR:
        return {"skipped": "too_early", "sent": 0, "failed": 0}
    day = moment.date()
    sent = 0
    failed = 0
    held: list[int] = []

    async def deliver(uid: int, *, fallback: bool) -> str:
        nonlocal sent, failed
        try:
            ok, reason = await send_links_notice(uid, fallback=fallback)
        except Exception as error:
            ok, reason = False, type(error).__name__
        if ok or reason == UNREACHABLE:
            async with async_session() as session:
                await _ensure_log_table(session)
                await _mark_sent(session, uid, day)
                await session.commit()
        if ok:
            sent += 1
        elif reason != UNREACHABLE and fallback:
            failed += 1
            print(f"❌ Карточка соцсетей: клиенту {uid} не доставлено ({reason})")
        elif not ok:
            failed += 1
        await asyncio.sleep(_GAP_SECONDS)
        return str(reason or "")

    async with async_session() as session:
        await _ensure_log_table(session)
        ids = await _client_ids(session)
        await session.commit()
    for uid in ids:
        async with async_session() as session:
            await _ensure_log_table(session)
            if await _already_sent(session, uid, day):
                await session.commit()
                continue
            await session.commit()
        reason = await deliver(uid, fallback=False)
        if widgets_blocked(reason):
            held.append(uid)
            if len(held) >= 3:
                print("📣 Соцсети: Telegram не принимает виджеты, оставшимся текст не шлём")
                return {
                    "skipped": "widgets_blocked",
                    "sent": sent,
                    "failed": failed,
                    "day": day.isoformat(),
                }
            continue
        for pending in held:
            await deliver(pending, fallback=True)
        held = []
        if reason not in ("widget", UNREACHABLE):
            await deliver(uid, fallback=True)
    for pending in held:
        await deliver(pending, fallback=True)
    return {"sent": sent, "failed": failed, "day": day.isoformat()}


async def start_links_widget_loop(interval_minutes: int = 30) -> None:
    wait = max(60, int(interval_minutes) * 60)
    print(f"📣 Цикл соцсетей: суббота после {SEND_HOUR}:00 Душанбе, все клиенты.")
    while True:
        try:
            result = await run_links_widget_wave()
            if result.get("sent"):
                print(f"📣 Соцсети: отправлено {result['sent']} ({result.get('day')})")
        except Exception as error:
            print(f"❌ Цикл соцсетей: {type(error).__name__}: {error}")
        await asyncio.sleep(wait)
