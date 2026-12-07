"""Уведомления админов Dropbot о новых объявлениях маркета."""

from __future__ import annotations

import os

from services.admin_access import _ADMINS

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
TELEGRAM_API_BASE = (os.getenv("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")


async def notify_admins_market_listing(listing_id: int, title: str, seller: str) -> None:
    if not BOT_TOKEN or not _ADMINS:
        return
    msg = (
        "🛒 <b>Новое объявление на модерации</b>\n\n"
        f"#{listing_id} «{title}»\n"
        f"Продавец: {seller}\n\n"
        "Откройте админ-панель → «🛒 Маркет (заявки)»"
    )
    try:
        import httpx

        async with httpx.AsyncClient(timeout=10) as client:
            for admin_id in list(_ADMINS):
                try:
                    await client.post(
                        f"{TELEGRAM_API_BASE}/bot{BOT_TOKEN}/sendMessage",
                        json={
                            "chat_id": admin_id,
                            "text": msg,
                            "parse_mode": "HTML",
                        },
                    )
                except Exception:
                    pass
    except Exception:
        pass
