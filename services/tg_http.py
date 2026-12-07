"""Отправка сообщений ботом через HTTP Bot API (из FastAPI, без aiogram)."""
from __future__ import annotations

import asyncio
import os
from typing import Optional

import httpx

from webapp.auth import BOT_TOKEN

TELEGRAM_API_BASE = (os.getenv("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")


def _retry_after(resp: httpx.Response) -> float:
    try:
        data = resp.json()
        val = (data.get("parameters") or {}).get("retry_after")
        if val is not None:
            return max(float(val), 0.5)
    except Exception:
        pass
    hdr = resp.headers.get("Retry-After")
    if hdr:
        try:
            return max(float(hdr), 0.5)
        except ValueError:
            pass
    return 1.0


def _photo_file_id(payload: dict) -> Optional[str]:
    result = payload.get("result") or {}
    photos = result.get("photo") or []
    if photos:
        return str(photos[-1].get("file_id") or "") or None
    return None


async def tg_send_message(chat_id: int, text: str, reply_markup: Optional[dict] = None) -> bool:
    if not BOT_TOKEN or not chat_id or not text:
        return False
    url = f"{TELEGRAM_API_BASE}/bot{BOT_TOKEN}/sendMessage"
    body = {"chat_id": chat_id, "text": text[:4096]}
    if reply_markup:
        body["reply_markup"] = reply_markup
    async with httpx.AsyncClient(timeout=20) as client:
        for _ in range(5):
            try:
                r = await client.post(url, json=body)
            except Exception:
                await asyncio.sleep(0.3)
                continue
            if r.status_code == 429:
                await asyncio.sleep(_retry_after(r))
                continue
            try:
                data = r.json()
            except Exception:
                return False
            return bool(data.get("ok"))
    return False


async def tg_send_photo(
    chat_id: int,
    *,
    file_id: Optional[str] = None,
    photo_bytes: Optional[bytes] = None,
    filename: str = "photo.jpg",
    content_type: str = "image/jpeg",
    caption: Optional[str] = None,
) -> Optional[str]:
    """Шлёт фото. Возвращает file_id при успехе (чтобы дальше не грузить байты)."""
    if not BOT_TOKEN or not chat_id:
        return None
    url = f"{TELEGRAM_API_BASE}/bot{BOT_TOKEN}/sendPhoto"
    data: dict = {"chat_id": str(chat_id)}
    if caption:
        data["caption"] = caption[:1024]
    async with httpx.AsyncClient(timeout=40) as client:
        for _ in range(5):
            try:
                if file_id:
                    r = await client.post(url, data={**data, "photo": file_id})
                elif photo_bytes:
                    files = {"photo": (filename, photo_bytes, content_type)}
                    r = await client.post(url, data=data, files=files)
                else:
                    return None
            except Exception:
                await asyncio.sleep(0.3)
                continue
            if r.status_code == 429:
                await asyncio.sleep(_retry_after(r))
                continue
            try:
                payload = r.json()
            except Exception:
                return None
            if not payload.get("ok"):
                return None
            return _photo_file_id(payload) or file_id or "ok"
    return None
