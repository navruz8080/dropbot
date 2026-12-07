"""Виджеты статуса посылок (Bot API 10.4): кому и что отправить.

Смена статуса уходит карточкой всем клиентам. Команды предпросмотра и карточка
в меню «Мои посылки» пока остаются у PILOT_USER_IDS.
"""
from __future__ import annotations

import asyncio
import os

import httpx
from sqlalchemy import text as sql_text

from database.db import async_session

def _log(msg: str) -> None:
    """Печать в лог API: без эмодзи, чтобы cp1252 на Windows не ронял задачу."""
    try:
        print(str(msg).encode('ascii', 'replace').decode('ascii'), flush=True)
    except Exception:
        pass

from services.parcel_widget_html import (
    AT_PVZ,
    IU,
    READY,
    TRANSIT,
    html_fits,
    package_word,
    status_headline,
    theme_status,
    widget_html,
)

__all__ = [
    "AT_PVZ",
    "IU",
    "READY",
    "TRANSIT",
    "NO_PACKAGES",
    "UNREACHABLE",
    "PILOT_USER_IDS",
    "QUIET_REASONS",
    "build_card",
    "html_fits",
    "is_pilot",
    "notify_iu_batch",
    "package_word",
    "send_parcel_widget",
    "send_preview",
    "send_status_notice",
    "status_headline",
]

PILOT_USER_IDS = {317295540, 7924880118, 8776557155}

# Не ошибки отправки: карточку слать некому или не о чем.
NO_PACKAGES = "no packages"
QUIET_REASONS = {NO_PACKAGES}
# Клиент остановил бота или чата нет: писать повторно бессмысленно.
UNREACHABLE = "unreachable"

# Подпись под карточкой. Её же Telegram показывает в пуше, в списке чатов и тем,
# у кого приложение ещё не умеет виджеты (без подписи там «сообщение не поддерживается»).
SEND_CAPTION = True
CAPTION_LIMIT = 1024

SEND_ATTEMPTS = 3
_UNREACHABLE_MARKS = (
    "blocked by the user",
    "chat not found",
    "user is deactivated",
    "can't initiate conversation",
    "peer_id_invalid",
)

_PREVIEW_TRACKS = (
    {"track": "YT1082456712301", "name": "Наушники"},
    {"track": "SF5144017902450", "name": "Кроссовки"},
    {"track": "JT5533890108332", "name": "Чехол"},
)


def is_pilot(user_id: int) -> bool:
    return int(user_id) in PILOT_USER_IDS


def is_unreachable(description: str | None) -> bool:
    text = (description or "").lower()
    return any(mark in text for mark in _UNREACHABLE_MARKS)


def widgets_blocked(description: str | None) -> bool:
    """Telegram отказал карточке целиком: старый клиент или метод закрыт для бота."""
    return "INPUT_MEDIA_WIDGET_NOT_ALLOWED" in str(description or "")


def build_card(
    tracks: list,
    status: str | None,
    pvz: str | None = None,
    count: int | None = None,
    lang: str | None = "ru",
) -> str:
    from services.forum_miniapp import mini_app_url

    total = count if count is not None else len(tracks)
    return widget_html(status, total, tracks, pvz, mini_app_url("packages"), lang)


def widget_request(
    chat_id: int,
    tracks: list,
    status: str | None,
    pvz: str | None = None,
    count: int | None = None,
    lang: str | None = "ru",
    with_caption: bool | None = None,
) -> dict | None:
    """Тело запроса sendWidget. None, если карточка не влезла в лимит площадки."""
    html = build_card(tracks, status, pvz, count, lang)
    if not html_fits(html):
        return None
    body = {"chat_id": int(chat_id), "html": html, "width": 0, "height": 0}
    if SEND_CAPTION if with_caption is None else with_caption:
        total = count if count is not None else len(tracks)
        body["caption"] = status_headline(status, total, pvz, lang)[:CAPTION_LIMIT]
    return body


async def chat_language(chat_id: int) -> str:
    """Язык того, кому пишем. Нет записи или база недоступна — русский."""
    try:
        async with async_session() as session:
            lang = (
                await session.execute(
                    sql_text("SELECT language FROM users WHERE user_id = :uid"),
                    {"uid": int(chat_id)},
                )
            ).scalar()
    except Exception as error:
        _log(f"lang client {chat_id}: {type(error).__name__}")
        return "ru"
    return str(lang or "ru")


async def load_active_packages(user_id: int) -> list[dict]:
    """Посылки клиента, которые ещё не выданы: самый поздний этап пути первым."""
    async with async_session() as session:
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT track_number, status, description, custom_label
                    FROM packages
                    WHERE user_id = :uid
                      AND UPPER(TRIM(COALESCE(status, ''))) NOT IN ('ISSUED', 'CANCELED', 'CANCELLED')
                    ORDER BY
                      CASE UPPER(TRIM(status))
                        WHEN 'READY_FOR_PICKUP' THEN 0
                        WHEN 'AT_PVZ' THEN 1
                        WHEN 'IN_TRANSIT' THEN 2
                        ELSE 3
                      END,
                      updated_at DESC NULLS LAST
                    LIMIT 200
                    """
                ),
                {"uid": int(user_id)},
            )
        ).fetchall()
    return [
        {
            "track": row.track_number,
            "status": row.status,
            "description": row.description,
            "custom_label": row.custom_label,
        }
        for row in rows
    ]


async def user_pvz_name(user_id: int) -> str:
    async with async_session() as session:
        name = (
            await session.execute(
                sql_text(
                    """
                    SELECT p.name
                    FROM users u
                    LEFT JOIN pvz p ON p.id = u.pvz_id
                    WHERE u.user_id = :uid
                    """
                ),
                {"uid": int(user_id)},
            )
        ).scalar()
    return str(name or "").strip()


async def _post_widget(
    chat_id: int,
    tracks: list,
    status: str | None,
    pvz: str | None = None,
    count: int | None = None,
    lang: str | None = "ru",
) -> tuple[bool, str]:
    return await post_widget_body(widget_request(chat_id, tracks, status, pvz, count, lang))


async def post_widget_body(body: dict | None) -> tuple[bool, str]:
    """Шлёт готовое тело sendWidget. Возвращает (ушло, описание ошибки)."""
    if body is None:
        return False, "widget too large"
    token = os.getenv("BOT_TOKEN", "")
    if not token:
        try:
            from webapp.auth import BOT_TOKEN as _auth_token
            token = _auth_token or ""
        except Exception:
            token = ""
    base = (os.getenv("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")
    if not token:
        return False, "no token"
    failure = "no answer"
    async with httpx.AsyncClient(timeout=20) as client:
        for _ in range(SEND_ATTEMPTS):
            try:
                response = await client.post(f"{base}/bot{token}/sendWidget", json=body)
                payload = response.json()
            except Exception as error:
                # Текст ошибки сети может содержать адрес с токеном, берём только её тип.
                failure = type(error).__name__
                await asyncio.sleep(0.5)
                continue
            if not isinstance(payload, dict):
                return False, "bad answer"
            if payload.get("ok"):
                return True, ""
            failure = str(payload.get("description") or "error")[:180]
            wait = (payload.get("parameters") or {}).get("retry_after")
            if response.status_code != 429 and wait is None:
                return False, failure
            await asyncio.sleep(min(max(float(wait or 1), 0.5), 30))
    return False, failure


async def send_parcel_widget(chat_id: int) -> tuple[bool, str]:
    """Карточка по живым посылкам клиента: показываем этап, который ближе всего к выдаче."""
    rows = await load_active_packages(chat_id)
    if not rows:
        return False, NO_PACKAGES
    stage = theme_status(rows[0]["status"])
    tracks = [row for row in rows if theme_status(row.get("status")) == stage]
    return await _post_widget(
        chat_id,
        tracks,
        stage,
        await user_pvz_name(chat_id),
        lang=await chat_language(chat_id),
    )


def _card_item(row) -> dict:
    if isinstance(row, dict):
        return {
            "track": str(row.get("track") or row.get("track_number") or ""),
            "name": row.get("name") or row.get("custom_label") or row.get("description") or "",
            "custom_label": row.get("custom_label") or "",
            "description": row.get("description") or "",
        }
    return {
        "track": str(getattr(row, "track_number", "") or getattr(row, "track", "") or ""),
        "custom_label": getattr(row, "custom_label", None) or "",
        "description": getattr(row, "description", None) or "",
    }


def _card_facts(rows, status: str | None, pvz: str | None) -> tuple[list[dict], str | None, str | None]:
    place = (pvz or "").strip()
    code = (status or "").strip().upper()
    tracks = []
    for row in rows:
        if not code:
            if isinstance(row, dict):
                code = str(row.get("status") or "")
            else:
                code = str(getattr(row, "status", "") or "")
        if not place:
            if isinstance(row, dict):
                place = str(row.get("pvz_name") or "").strip()
            else:
                place = str(getattr(row, "pvz_name", "") or "").strip()
        tracks.append(_card_item(row))
    return tracks, code or None, place or None


async def send_status_notice(
    chat_id: int,
    rows,
    status: str | None = None,
    pvz: str | None = None,
) -> tuple[bool, str]:
    """Сообщение о статусе любому клиенту: карточка, а если она не ушла — та же фраза текстом.

    Возвращает (доставлено, чем): "widget", "text", UNREACHABLE или текст ошибки.
    """
    from services.tg_http import tg_send_message

    target = int(chat_id)
    tracks, code, place = _card_facts(rows, status, pvz)
    lang = await chat_language(target)
    ok, error = await _post_widget(target, tracks, code, place, len(tracks), lang)
    if ok:
        return True, "widget"
    if is_unreachable(error):
        return False, UNREACHABLE
    _log(f"status card for {target} failed ({error}), sending text")
    try:
        if await tg_send_message(target, status_headline(code, len(tracks), place, lang)):
            return True, "text"
    except Exception as text_error:
        return False, type(text_error).__name__
    return False, error or "send failed"


async def send_preview(chat_id: int, status: str) -> tuple[bool, str]:
    place = await user_pvz_name(chat_id)
    return await _post_widget(
        int(chat_id),
        list(_PREVIEW_TRACKS),
        status,
        place,
        lang=await chat_language(chat_id),
    )


def _iu_ids(package_ids: list[int]) -> list[int]:
    ids: list[int] = []
    for raw in package_ids:
        try:
            value = int(raw)
        except (TypeError, ValueError):
            continue
        if value > 0 and value not in ids:
            ids.append(value)
    return ids


async def plan_iu_batch(package_ids: list[int]) -> tuple[dict[int, list], int]:
    """Кому слать карточку «принят в Иу». Сеть здесь не трогаем."""
    ids = _iu_ids(package_ids)
    if not ids:
        return {}, 0
    async with async_session() as session:
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT p.id, p.user_id, p.track_number, p.description, p.custom_label,
                           p.status, pvz.name AS pvz_name
                    FROM packages p
                    LEFT JOIN pvz ON pvz.id = p.pvz_id
                    WHERE p.id = ANY(:ids)
                      AND UPPER(TRIM(COALESCE(p.status, ''))) = 'IU_STOCK'
                    """
                ),
                {"ids": ids},
            )
        ).fetchall()
    groups: dict[int, list] = {}
    for row in rows:
        uid = int(row.user_id or 0)
        if uid:
            groups.setdefault(uid, []).append(row)
    return groups, len(rows)


async def deliver_iu_batch(groups: dict[int, list]) -> dict:
    """Карточка статуса каждому клиенту. Если клиент её не показывает — та же фраза текстом."""
    widgets = 0
    texts = 0
    for uid, items in groups.items():
        place = ""
        for item in items:
            place = str(getattr(item, "pvz_name", "") or "").strip()
            if place:
                break
        try:
            ok, reason = await send_status_notice(uid, items, status=IU, pvz=place)
        except Exception as error:
            ok, reason = False, type(error).__name__
        if ok and reason == "widget":
            widgets += 1
        elif ok:
            texts += 1
        elif reason != UNREACHABLE:
            _log(f"IU intake: client {uid} not delivered ({reason})")
        await asyncio.sleep(0.05)
    _log(f"IU intake: widgets {widgets}, texts {texts}, clients {len(groups)}")
    return {"widgets": widgets, "texts": texts, "users": widgets + texts}


async def notify_iu_batch(package_ids: list[int]) -> dict:
    groups, packages = await plan_iu_batch(package_ids)
    result = await deliver_iu_batch(groups)
    result["packages"] = packages
    return result
