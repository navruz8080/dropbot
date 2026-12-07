"""Ежедневная карточка «пригласи друга». Всем клиентам, после 18:00 по Душанбе."""
from __future__ import annotations

import asyncio
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

from sqlalchemy import text as sql_text

from database.db import async_session
from services import parcel_widget
from services.invite_widget_html import invite_html
from services.invite_widget_text import invite_caption, invite_ui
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
    "NOT_PILOT",
    "SEND_HOUR",
    "invite_request",
    "referral_link",
    "run_invite_widget_wave",
    "send_invite_notice",
    "share_invite_url",
    "start_invite_widget_loop",
    "wants_invite_card",
]

NOT_PILOT = "not pilot"
SEND_HOUR = 18  # Asia/Dushanbe
# Лимит TelegramWidget.openTelegramLink.
_SHARE_URL_LIMIT = 256
_TZ = ZoneInfo("Asia/Dushanbe")


def wants_invite_card(chat_id: int | None) -> bool:
    """Карточку «пригласи друга» шлём любому клиенту с валидным chat_id."""
    try:
        return int(chat_id or 0) > 0
    except (TypeError, ValueError):
        return False


def referral_link(user_id: int) -> str:
    from services.forum_miniapp import BOT_USERNAME

    return f"https://t.me/{BOT_USERNAME}?start=ref{int(user_id)}"


def share_invite_url(user_id: int, lang: str | None = "ru") -> str:
    """Ссылка t.me/share — открывает выбор чата/контакта с персональным ref."""
    link = referral_link(user_id)
    text = invite_ui(lang)["share"]
    full = (
        "https://t.me/share/url"
        f"?url={quote(link, safe='')}"
        f"&text={quote(text, safe='')}"
    )
    if len(full) <= _SHARE_URL_LIMIT:
        return full
    return f"https://t.me/share/url?url={quote(link, safe='')}"


def invite_request(
    chat_id: int,
    lang: str | None = "ru",
    with_caption: bool | None = None,
) -> dict | None:
    share = share_invite_url(chat_id, lang)
    html = invite_html(share, lang)
    if not html_fits(html):
        return None
    body = {"chat_id": int(chat_id), "html": html, "width": 0, "height": 0}
    if parcel_widget.SEND_CAPTION if with_caption is None else with_caption:
        body["caption"] = invite_caption(lang)[:CAPTION_LIMIT]
    return body


async def send_invite_notice(chat_id: int, *, fallback: bool = True) -> tuple[bool, str]:
    """Карточка-призыв; кнопка шарит персональную ref-ссылку контактам.

    fallback=False оставляет отказ Telegram как есть, без текста с кнопкой.
    """
    from services.tg_http import tg_send_message

    if not wants_invite_card(chat_id):
        return False, NOT_PILOT
    target = int(chat_id)
    lang = await chat_language(target)
    share = share_invite_url(target, lang)
    ok, error = await post_widget_body(invite_request(target, lang))
    if ok:
        return True, "widget"
    if is_unreachable(error):
        return False, UNREACHABLE
    if not fallback:
        print(f"❌ Карточка invite для {target} не ушла ({error})")
        return False, error or "send failed"
    print(f"❌ Карточка invite для {target} не ушла ({error}), шлём текстом")
    markup = {"inline_keyboard": [[{"text": invite_ui(lang)["button"], "url": share}]]}
    if await tg_send_message(target, invite_caption(lang), markup):
        return True, "text"
    return False, error or "send failed"


async def _ensure_log_table(session) -> None:
    await session.execute(
        sql_text(
            """
            CREATE TABLE IF NOT EXISTS invite_widget_log (
                user_id BIGINT NOT NULL,
                day DATE NOT NULL,
                sent_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                PRIMARY KEY (user_id, day)
            )
            """
        )
    )


async def _already_sent(session, user_id: int, day) -> bool:
    row = (
        await session.execute(
            sql_text(
                """
                SELECT 1 FROM invite_widget_log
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
            INSERT INTO invite_widget_log (user_id, day, sent_at)
            VALUES (:uid, :day, NOW())
            ON CONFLICT (user_id, day) DO NOTHING
            """
        ),
        {"uid": int(user_id), "day": day},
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


async def run_invite_widget_wave(now: datetime | None = None) -> dict:
    """Раз в календарный день Душанбе шлёт карточку всем клиентам (после SEND_HOUR)."""
    moment = now or datetime.now(_TZ)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=_TZ)
    else:
        moment = moment.astimezone(_TZ)
    if moment.hour < SEND_HOUR:
        return {"skipped": "too_early", "sent": 0, "failed": 0}
    day = moment.date()
    sent = 0
    failed = 0
    held: list[int] = []

    async def deliver(uid: int, *, fallback: bool) -> str:
        nonlocal sent, failed
        try:
            ok, reason = await send_invite_notice(uid, fallback=fallback)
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
            print(f"❌ Invite-виджет: клиенту {uid} не доставлено ({reason})")
        elif not ok:
            failed += 1
        await asyncio.sleep(0.05)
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
                print("🎁 Invite: Telegram не принимает виджеты, оставшимся текст не шлём")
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


async def start_invite_widget_loop(interval_minutes: int = 30) -> None:
    wait = max(60, int(interval_minutes) * 60)
    print(f"🎁 Цикл invite-виджета: после {SEND_HOUR}:00 Душанбе, раз в день, все клиенты.")
    while True:
        try:
            result = await run_invite_widget_wave()
            if result.get("sent"):
                print(f"🎁 Invite-виджет: отправлено {result['sent']} ({result.get('day')})")
        except Exception as error:
            print(f"❌ Цикл invite-виджета: {type(error).__name__}: {error}")
        await asyncio.sleep(wait)
