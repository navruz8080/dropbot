"""Статистика, рефералы и Excel-экспорты админки Mini App."""
from __future__ import annotations

import os
import secrets
import time
from threading import Lock

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response

from webapp.auth import BOT_TOKEN, TelegramUser, get_current_user
from services.admin_access import is_bot_admin
from services.admin_reports import get_admin_referrals, get_admin_stats
from services.admin_export import (
    export_orders_to_excel,
    export_packages_to_excel,
    export_referrals_to_excel,
    export_users_to_excel,
)

TELEGRAM_API_BASE = (os.getenv("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")
PUBLIC_API_BASE = (os.getenv("PUBLIC_API_BASE") or "https://api.dropwork.work").rstrip("/")
EXPORT_TOKEN_TTL = 15 * 60

router = APIRouter(prefix="/admin", tags=["admin-reports"])

_EXPORTS = {
    "users": export_users_to_excel,
    "orders": export_orders_to_excel,
    "packages": export_packages_to_excel,
    "referrals": export_referrals_to_excel,
}

_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

_CAPTIONS = {
    "users": "Экспорт пользователей",
    "orders": "Экспорт заказов",
    "packages": "Экспорт посылок",
    "referrals": "Экспорт рефералов",
}

_tokens: dict[str, dict] = {}
_tokens_lock = Lock()


def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


def _purge_tokens(now: float | None = None) -> None:
    now = time.time() if now is None else now
    dead = [key for key, meta in _tokens.items() if meta["expires"] <= now]
    for key in dead:
        _tokens.pop(key, None)


def _store_export(path: str, filename: str, chat_id: int) -> str:
    token = secrets.token_urlsafe(24)
    with _tokens_lock:
        _purge_tokens()
        _tokens[token] = {
            "path": os.path.abspath(path),
            "filename": filename,
            "chat_id": int(chat_id),
            "expires": time.time() + EXPORT_TOKEN_TTL,
        }
    return token


def _public_download_url(token: str) -> str:
    return f"{PUBLIC_API_BASE}/api/v1/admin/exports/file/{token}"


def _file_response(path: str, filename: str) -> FileResponse:
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Access-Control-Allow-Origin": "https://web.telegram.org",
        "Cache-Control": "private, no-store",
    }
    return FileResponse(
        path,
        filename=filename,
        media_type=_XLSX,
        headers=headers,
    )


async def _build_export(kind: str, chat_id: int) -> dict:
    fn = _EXPORTS.get(kind)
    if not fn:
        raise HTTPException(status_code=400, detail="Неизвестный экспорт")
    path = await fn()
    if not path or not os.path.isfile(path):
        raise HTTPException(status_code=500, detail="Файл экспорта не создан")
    abs_path = os.path.abspath(path)
    size = os.path.getsize(abs_path)
    if size < 80:
        raise HTTPException(status_code=500, detail="Экспорт пустой")
    filename = os.path.basename(abs_path)
    token = _store_export(abs_path, filename, chat_id)
    return {
        "ok": True,
        "kind": kind,
        "filename": filename,
        "bytes": size,
        "path": abs_path,
        "token": token,
        "download_url": _public_download_url(token),
        "caption": _CAPTIONS.get(kind, filename),
    }


@router.get("/stats")
async def admin_stats(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    return await get_admin_stats()


@router.get("/referrals")
async def admin_referrals(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    return await get_admin_referrals()


async def _send_xlsx_to_chat(chat_id: int, path: str, filename: str, caption: str) -> None:
    if not BOT_TOKEN:
        raise HTTPException(status_code=503, detail="BOT_TOKEN не задан")
    bases = []
    if TELEGRAM_API_BASE:
        bases.append(TELEGRAM_API_BASE)
    if "api.telegram.org" not in TELEGRAM_API_BASE:
        bases.append("https://api.telegram.org")

    last_error = ""
    with open(path, "rb") as f:
        raw = f.read()

    for base in bases:
        url = f"{base}/bot{BOT_TOKEN}/sendDocument"
        files = {"document": (filename, raw, _XLSX)}
        data = {"chat_id": str(chat_id), "caption": (caption or filename)[:1024]}
        try:
            async with httpx.AsyncClient(timeout=12) as client:
                r = await client.post(url, data=data, files=files)
        except httpx.HTTPError as exc:
            last_error = f"{type(exc).__name__}: {exc}"[:240]
            continue
        if r.status_code == 200:
            return
        last_error = f"HTTP {r.status_code}: {r.text[:200]}"
    raise HTTPException(
        status_code=502,
        detail=(
            "С сервера нет доступа к Telegram API "
            f"({last_error or 'timeout'}). Файл можно скачать в приложении."
        ),
    )


@router.get("/exports/file/{token}")
async def admin_export_file(token: str):
    """Публичная ссылка для Telegram.WebApp.downloadFile / openLink."""
    with _tokens_lock:
        _purge_tokens()
        meta = _tokens.get(token)
    if not meta:
        raise HTTPException(status_code=404, detail="Ссылка устарела, сделайте экспорт ещё раз")
    path = meta["path"]
    filename = meta["filename"]
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Файл уже удалён")
    return _file_response(path, filename)


@router.options("/exports/file/{token}")
async def admin_export_file_options(token: str):
    return Response(
        status_code=204,
        headers={
            "Access-Control-Allow-Origin": "https://web.telegram.org",
            "Access-Control-Allow-Methods": "GET, OPTIONS",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Max-Age": "86400",
        },
    )


@router.post("/exports/{kind}/prepare")
async def admin_export_prepare(kind: str, user: TelegramUser = Depends(get_current_user)):
    """Создаёт Excel и выдаёт HTTPS-ссылку для скачивания в Mini App."""
    _require_admin(user)
    return await _build_export(kind, user.id)


@router.get("/exports/{kind}")
async def admin_export(kind: str, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    info = await _build_export(kind, user.id)
    return _file_response(info["path"], info["filename"])


@router.post("/exports/{kind}/send")
async def admin_export_send(kind: str, user: TelegramUser = Depends(get_current_user)):
    """Генерирует Excel и шлёт документ в чат админа. При недоступности Telegram — ссылка на скачивание."""
    _require_admin(user)
    info = await _build_export(kind, user.id)
    try:
        await _send_xlsx_to_chat(user.id, info["path"], info["filename"], info["caption"])
        payload = {**info, "sent": True}
    except HTTPException as exc:
        if exc.status_code not in (502, 503):
            raise
        payload = {
            **info,
            "sent": False,
            "download_only": True,
            "message": exc.detail,
        }
    payload.pop("path", None)
    return payload
