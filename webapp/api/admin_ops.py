"""Админка Mini App: очередь доп. услуг, рассылка, счётчики хаба."""
from __future__ import annotations

import asyncio
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import text

from database.db import async_session
from services.additional_services import (
    get_admin_service_requests,
    status_label,
    update_service_request_status,
)
from services.admin_access import is_bot_admin
from services.partner_requests import (
    STATUSES as PARTNER_STATUSES,
    count_new_partner_requests,
    list_partner_requests,
    set_partner_status,
)
from services.tg_http import tg_send_message, tg_send_photo
from webapp.auth import TelegramUser, get_current_user

router = APIRouter(prefix="/admin", tags=["admin-ops"])

_SERVICE_STATUSES = ("new", "in_progress", "done", "cancelled")
_BCAST_LANGS = ("ru", "tj", "uz")
_PHOTO_TYPES = {
    "image/jpeg": "photo.jpg",
    "image/jpg": "photo.jpg",
    "image/png": "photo.png",
    "image/webp": "photo.webp",
    "image/gif": "photo.gif",
}
_PHOTO_MAX = 10 * 1024 * 1024
_broadcast_lock = asyncio.Lock()

def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


def _iso(dt):
    if dt is None:
        return None
    if hasattr(dt, "isoformat"):
        return dt.isoformat()
    return str(dt)


def _lang_of(value: Optional[str]) -> str:
    code = (value or "ru").lower()
    if code == "tg":
        return "tj"
    return code if code in {"ru", "tj", "uz"} else "ru"


def _service_item(row: dict, ui_lang: str) -> dict:
    names = row.get("service_name") or {}
    lang = _lang_of(ui_lang)
    name = names.get(lang) or names.get("ru") or row.get("service_key")
    st = str(row.get("status") or "new")
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "track_number": row["track_number"],
        "service_key": row["service_key"],
        "service_name": name,
        "loyalty_level": row.get("loyalty_level"),
        "declared_value": row.get("declared_value"),
        "comment": row.get("comment"),
        "base_price": row.get("base_price"),
        "discount_percent": row.get("discount_percent"),
        "final_price": row.get("final_price"),
        "status": st,
        "status_label": status_label(st, lang),
        "created_at": _iso(row.get("created_at")),
        "full_name": row.get("full_name"),
        "user_code": row.get("user_code"),
        "phone": row.get("phone"),
    }


class ServiceStatusBody(BaseModel):
    status: str


@router.get("/inbox")
async def admin_inbox(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    services_new = 0
    market_pending = 0
    async with async_session() as session:
        try:
            services_new = int(
                (
                    await session.execute(
                        text("SELECT COUNT(*) FROM service_requests WHERE status = 'new'")
                    )
                ).scalar()
                or 0
            )
        except Exception:
            services_new = 0
        try:
            market_pending = int(
                (
                    await session.execute(
                        text("SELECT COUNT(*) FROM market_listings WHERE status = 'pending'")
                    )
                ).scalar()
                or 0
            )
        except Exception:
            market_pending = 0
    try:
        partners_new = await count_new_partner_requests()
    except Exception:
        partners_new = 0
    try:
        from services.review_store import pending_count

        reviews_pending = await pending_count()
    except Exception:
        reviews_pending = 0
    return {
        "services_new": services_new,
        "market_pending": market_pending,
        "partners_new": partners_new,
        "reviews_pending": reviews_pending,
    }


@router.get("/partners")
async def admin_partners(
    user: TelegramUser = Depends(get_current_user),
    status: Optional[str] = Query(None),
):
    _require_admin(user)
    chosen = (status or "").strip() or None
    if chosen in ("all",):
        chosen = None
    if chosen and chosen not in PARTNER_STATUSES:
        raise HTTPException(status_code=400, detail="Неизвестный статус")
    return await list_partner_requests(status=chosen)


@router.patch("/partners/{request_id:int}")
async def admin_partner_set_status(
    request_id: int,
    body: ServiceStatusBody,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    new_status = (body.status or "").strip()
    if new_status not in ("done", "cancelled"):
        raise HTTPException(status_code=400, detail="Неизвестный статус")
    updated = await set_partner_status(request_id, new_status)
    if not updated:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    return {"ok": True}


@router.get("/services")
async def admin_services(
    user: TelegramUser = Depends(get_current_user),
    status: Optional[str] = Query(None),
    lang: Optional[str] = Query(None),
):
    _require_admin(user)
    st = (status or "").strip() or None
    if st in ("all",):
        st = None
    if st and st not in _SERVICE_STATUSES:
        raise HTTPException(status_code=400, detail="Неизвестный статус")
    rows = await get_admin_service_requests(limit=80, status=st)
    ui_lang = _lang_of(lang) if lang else _lang_of(getattr(user, "language", None))
    return [_service_item(r, ui_lang) for r in rows]


@router.patch("/services/{request_id:int}")
async def admin_service_set_status(
    request_id: int,
    body: ServiceStatusBody,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    new_status = (body.status or "").strip()
    if new_status not in _SERVICE_STATUSES:
        raise HTTPException(status_code=400, detail="Неизвестный статус")
    updated = await update_service_request_status(
        request_id, new_status, changed_by=int(user.id)
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    from services.inbox import deliver_note

    await deliver_note(
        int(updated["user_id"]),
        "service",
        {
            "id": int(updated["id"]),
            "track": str(updated["track_number"] or ""),
            "status": str(updated["status"] or ""),
        },
    )
    return {"ok": True, "id": updated["id"], "status": updated["status"]}


async def _broadcast_user_ids(segment: str, pvz_id: Optional[int]) -> list[int]:
    if segment in ("giveaway", "giveaway_no_ref"):
        raise HTTPException(status_code=400, detail="Конкурсная рассылка остаётся в Telegram")
    async with async_session() as session:
        if segment == "inactive":
            result = await session.execute(
                text(
                    """
                    SELECT u.user_id
                    FROM users u
                    LEFT JOIN orders o
                      ON o.user_id = u.user_id
                     AND o.created_at >= NOW() - INTERVAL '3 months'
                    WHERE o.user_id IS NULL
                    """
                )
            )
        elif segment in _BCAST_LANGS:
            result = await session.execute(
                text(
                    """
                    SELECT user_id
                    FROM users
                    WHERE LOWER(COALESCE(language, 'ru')) = :lang
                    """
                ),
                {"lang": segment},
            )
        elif segment == "pvz":
            if pvz_id is None:
                raise HTTPException(status_code=400, detail="Выберите ПВЗ")
            result = await session.execute(
                text("SELECT user_id FROM users WHERE pvz_id = :pvz_id"),
                {"pvz_id": int(pvz_id)},
            )
        elif segment == "all":
            result = await session.execute(text("SELECT user_id FROM users"))
        else:
            raise HTTPException(status_code=400, detail="Неизвестный сегмент")
        return [int(r[0]) for r in result.fetchall() if r[0]]


def _segment_label(segment: str, pvz_name: Optional[str] = None) -> str:
    if segment == "all":
        return "Все пользователи"
    if segment in _BCAST_LANGS:
        return f"Язык: {segment.upper()}"
    if segment == "inactive":
        return "Неактивные > 3 месяцев"
    if segment == "pvz":
        return f"ПВЗ: {pvz_name}" if pvz_name else "ПВЗ"
    return segment


@router.get("/broadcast")
async def admin_broadcast_meta(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    counts = {"all": 0, "ru": 0, "tj": 0, "uz": 0, "inactive": 0}
    pvz_rows: list[dict] = []
    async with async_session() as session:
        counts["all"] = int((await session.execute(text("SELECT COUNT(*) FROM users"))).scalar() or 0)
        for lang_code in _BCAST_LANGS:
            counts[lang_code] = int(
                (
                    await session.execute(
                        text(
                            """
                            SELECT COUNT(*)
                            FROM users
                            WHERE LOWER(COALESCE(language, 'ru')) = :lang
                            """
                        ),
                        {"lang": lang_code},
                    )
                ).scalar()
                or 0
            )
        counts["inactive"] = int(
            (
                await session.execute(
                    text(
                        """
                        SELECT COUNT(*)
                        FROM users u
                        LEFT JOIN orders o
                          ON o.user_id = u.user_id
                         AND o.created_at >= NOW() - INTERVAL '3 months'
                        WHERE o.user_id IS NULL
                        """
                    )
                )
            ).scalar()
            or 0
        )
        pvz = (
            await session.execute(
                text(
                    """
                    SELECT p.id, p.name, COUNT(u.user_id) AS users_count
                    FROM pvz p
                    LEFT JOIN users u ON u.pvz_id = p.id
                    WHERE COALESCE(p.is_active, TRUE)
                    GROUP BY p.id, p.name
                    ORDER BY p.id
                    """
                )
            )
        ).fetchall()
        pvz_rows = [
            {"id": int(r[0]), "name": str(r[1] or f"ПВЗ {r[0]}"), "users_count": int(r[2] or 0)}
            for r in pvz
        ]
    return {"counts": counts, "pvz": pvz_rows}


async def _read_photo(photo: Optional[UploadFile]) -> tuple[Optional[bytes], str, str]:
    if photo is None:
        return None, "", ""
    name = (photo.filename or "").strip()
    if not name:
        return None, "", ""
    ctype = (photo.content_type or "").split(";")[0].strip().lower()
    filename = _PHOTO_TYPES.get(ctype)
    if not filename:
        lower = name.lower()
        if lower.endswith(".png"):
            filename, ctype = "photo.png", "image/png"
        elif lower.endswith(".webp"):
            filename, ctype = "photo.webp", "image/webp"
        elif lower.endswith(".gif"):
            filename, ctype = "photo.gif", "image/gif"
        elif lower.endswith(".jpg") or lower.endswith(".jpeg"):
            filename, ctype = "photo.jpg", "image/jpeg"
        else:
            raise HTTPException(status_code=400, detail="Нужно фото JPEG, PNG, WebP или GIF")
    raw = await photo.read()
    if not raw:
        return None, "", ""
    if len(raw) > _PHOTO_MAX:
        raise HTTPException(status_code=400, detail="Фото больше 10 МБ")
    return raw, filename, ctype


async def _send_broadcast(
    user_ids: list[int],
    text_msg: str,
    photo_bytes: Optional[bytes],
    filename: str,
    ctype: str,
) -> tuple[int, int]:
    ok = 0
    file_id: Optional[str] = None
    caption = text_msg[:1024] if photo_bytes else None
    for uid in user_ids:
        sent = False
        if photo_bytes:
            got = await tg_send_photo(
                uid,
                file_id=file_id,
                photo_bytes=None if file_id else photo_bytes,
                filename=filename,
                content_type=ctype,
                caption=caption,
            )
            if got:
                sent = True
                if got not in ("ok",) and len(got) > 8:
                    file_id = got
        else:
            sent = await tg_send_message(uid, text_msg)
        if sent:
            ok += 1
        await asyncio.sleep(0.04)
    return ok, len(user_ids)


async def _pvz_name(pvz_id: Optional[int]) -> Optional[str]:
    if pvz_id is None:
        return None
    async with async_session() as session:
        row = (
            await session.execute(text("SELECT name FROM pvz WHERE id = :id"), {"id": int(pvz_id)})
        ).first()
    return str(row[0]) if row else None


def _optional_int(value) -> Optional[int]:
    if value in (None, "", "null"):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Некорректный ПВЗ")


def _parse_segment(segment: str, pvz_id) -> tuple[str, Optional[int]]:
    seg = (segment or "all").strip().lower()
    if seg in ("giveaway", "giveaway_no_ref"):
        raise HTTPException(status_code=400, detail="Конкурсная рассылка остаётся в Telegram")
    pid = _optional_int(pvz_id)
    if seg == "pvz" and pid is None:
        raise HTTPException(status_code=400, detail="Выберите ПВЗ")
    if seg not in ("all", "inactive", "pvz") and seg not in _BCAST_LANGS:
        raise HTTPException(status_code=400, detail="Неизвестный сегмент")
    return seg, pid


@router.post("/broadcast/test")
async def admin_broadcast_test(
    user: TelegramUser = Depends(get_current_user),
    segment: str = Form("all"),
    pvz_id: Optional[str] = Form(None),
    text: str = Form(""),
    photo: Optional[UploadFile] = File(None),
):
    _require_admin(user)
    _parse_segment(segment, pvz_id)
    msg = (text or "").strip()
    photo_bytes, filename, ctype = await _read_photo(photo)
    if not msg and not photo_bytes:
        raise HTTPException(status_code=400, detail="Введите текст или добавьте фото")
    if photo_bytes and len(msg) > 1024:
        raise HTTPException(status_code=400, detail="Подпись к фото — до 1024 символов")
    if not photo_bytes and len(msg) > 4096:
        raise HTTPException(status_code=400, detail="Текст длиннее 4096 символов")
    ok, total = await _send_broadcast([int(user.id)], msg, photo_bytes, filename, ctype)
    return {"ok": True, "sent": ok, "total": total, "test": True}


@router.post("/broadcast/send")
async def admin_broadcast_send(
    user: TelegramUser = Depends(get_current_user),
    segment: str = Form("all"),
    pvz_id: Optional[str] = Form(None),
    text: str = Form(""),
    confirm: str = Form("0"),
    photo: Optional[UploadFile] = File(None),
):
    _require_admin(user)
    if str(confirm).strip().lower() not in ("1", "true", "yes"):
        raise HTTPException(status_code=400, detail="Подтвердите отправку")
    seg, pid = _parse_segment(segment, pvz_id)
    msg = (text or "").strip()
    photo_bytes, filename, ctype = await _read_photo(photo)
    if not msg and not photo_bytes:
        raise HTTPException(status_code=400, detail="Введите текст или добавьте фото")
    if photo_bytes and len(msg) > 1024:
        raise HTTPException(status_code=400, detail="Подпись к фото — до 1024 символов")
    if not photo_bytes and len(msg) > 4096:
        raise HTTPException(status_code=400, detail="Текст длиннее 4096 символов")
    try:
        await asyncio.wait_for(_broadcast_lock.acquire(), timeout=0.05)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=409, detail="Рассылка уже идёт")
    try:
        user_ids = await _broadcast_user_ids(seg, pid)
        if not user_ids:
            raise HTTPException(status_code=400, detail="В сегменте нет получателей")
        ok, total = await _send_broadcast(user_ids, msg, photo_bytes, filename, ctype)
    finally:
        _broadcast_lock.release()
    label = _segment_label(seg, await _pvz_name(pid))
    return {"ok": True, "sent": ok, "total": total, "segment": label}
