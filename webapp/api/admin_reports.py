"""Статистика, рефералы и Excel-экспорты админки Mini App."""
import os

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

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


def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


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
            async with httpx.AsyncClient(timeout=20) as client:
                r = await client.post(url, data=data, files=files)
        except httpx.HTTPError as exc:
            last_error = f"{type(exc).__name__}: {exc}"[:240]
            continue
        if r.status_code == 200:
            return
        last_error = f"HTTP {r.status_code}: {r.text[:200]}"
    raise HTTPException(
        status_code=502,
        detail=f"Не удалось отправить в Telegram ({last_error or 'нет связи'}). Скачайте файл вручную.",
    )


@router.get("/exports/{kind}")
async def admin_export(kind: str, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    fn = _EXPORTS.get(kind)
    if not fn:
        raise HTTPException(status_code=400, detail="Неизвестный экспорт")
    path = await fn()
    filename = os.path.basename(path)
    return FileResponse(path, filename=filename, media_type=_XLSX)


@router.post("/exports/{kind}/send")
async def admin_export_send(kind: str, user: TelegramUser = Depends(get_current_user)):
    """Генерирует Excel и шлёт документ в чат админа — WebView часто ломает скачивание."""
    _require_admin(user)
    fn = _EXPORTS.get(kind)
    if not fn:
        raise HTTPException(status_code=400, detail="Неизвестный экспорт")
    path = await fn()
    if not path or not os.path.isfile(path):
        raise HTTPException(status_code=500, detail="Файл экспорта не создан")
    size = os.path.getsize(path)
    if size < 80:
        raise HTTPException(status_code=500, detail="Экспорт пустой")
    filename = os.path.basename(path)
    caption = _CAPTIONS.get(kind, filename)
    await _send_xlsx_to_chat(user.id, path, filename, caption)
    return {"ok": True, "filename": filename, "bytes": size}
