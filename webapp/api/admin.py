"""
Админское API Mini App: приёмка посылок на складе Иу.
"""
import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.db import async_session
from sqlalchemy import text
from webapp.auth import TelegramUser, get_current_user
from services.admin_access import is_bot_admin
from services.admin_packages import (
    admin_add_package_to_user,
    get_users_received_today,
    promote_awaiting_package_to_iu_stock,
    update_package_status,
    update_package_track_number,
)
from services.admin_user_lookup import lookup_users_for_package_add
from services import admin_boxes as boxes_svc

logger = logging.getLogger(__name__)
# Фоновая отправка карточек: задача не должна исчезнуть, пока uvicorn её не дождёт.
_intake_sends: set[asyncio.Task] = set()

router = APIRouter(prefix="/admin", tags=["admin"])

CATEGORIES = [
    {"key": "clothes", "label": "Одежда"},
    {"key": "accessories", "label": "Аксессуары"},
    {"key": "shoes", "label": "Обувь"},
    {"key": "gadgets", "label": "Гаджеты"},
]
_CATEGORY_LABELS = {c["key"]: c["label"] for c in CATEGORIES}


def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


def _user_payload(row) -> dict:
    return {
        "user_id": int(row[0]),
        "full_name": row[1],
        "phone": row[2] if len(row) > 2 else None,
        "pvz_id": row[3] if len(row) > 3 else None,
        "user_code": row[4] if len(row) > 4 else None,
    }


class IntakeRequest(BaseModel):
    track_number: str
    user_id: int
    category: Optional[str] = None
    description: Optional[str] = None


class TrackEditRequest(BaseModel):
    track_number: str


class StatusEditRequest(BaseModel):
    status: str


class BoxOpenRequest(BaseModel):
    pvz_id: int


class IntakeFinishRequest(BaseModel):
    package_ids: list[int]


def _iso(dt):
    if dt is None:
        return None
    if hasattr(dt, "isoformat"):
        return dt.isoformat()
    return str(dt)


def _num(v):
    if v is None:
        return 0
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0


def _int_or_none(v):
    if v is None:
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _pkg_payload(row) -> dict:
    return {
        "id": int(row[0]),
        "track_number": row[1],
        "status": (row[2] or "").strip() if row[2] else None,
        "description": row[3],
        "created_at": _iso(row[4]) if len(row) > 4 else None,
        "weight": _num(row[5]) if len(row) > 5 and row[5] is not None else None,
        "pvz_id": _int_or_none(row[6]) if len(row) > 6 else None,
        "box_code": row[7] if len(row) > 7 else None,
        "user_id": _int_or_none(row[8]) if len(row) > 8 else None,
    }


@router.get("/whoami")
async def whoami(user: TelegramUser = Depends(get_current_user)):
    return {"is_admin": is_bot_admin(user), "categories": CATEGORIES}


@router.get("/packages/lookup")
async def lookup_package(
    track: str = Query(..., min_length=3),
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    track = track.strip()
    async with async_session() as session:
        row = (
            await session.execute(
                text(
                    """
                    SELECT
                        p.id, p.track_number, p.status, p.user_id, p.description, p.pvz_id,
                        u.full_name, u.phone, u.user_code, u.pvz_id
                    FROM packages p
                    LEFT JOIN users u ON u.user_id = p.user_id
                    WHERE p.track_number = :t
                    LIMIT 1
                    """
                ),
                {"t": track},
            )
        ).first()

    if not row:
        return {
            "found": False,
            "track_number": track,
            "action": "create",
            "status": None,
            "package_id": None,
            "owner": None,
        }

    status = (row[2] or "").strip().upper()
    owner = None
    if row[3]:
        owner = {
            "user_id": int(row[3]),
            "full_name": row[6],
            "phone": row[7],
            "user_code": row[8],
            "pvz_id": row[9] if row[9] is not None else row[5],
        }

    if status == "AWAITING_IU":
        action = "promote"
    else:
        action = "duplicate"

    return {
        "found": True,
        "track_number": row[1],
        "action": action,
        "status": status,
        "package_id": int(row[0]),
        "description": row[4],
        "owner": owner,
    }


@router.get("/users/search")
async def search_users(
    q: str = Query(..., min_length=1),
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    async with async_session() as session:
        rows = await lookup_users_for_package_add(session, q)
    return [_user_payload(r) for r in rows]


@router.get("/users/frequent")
async def frequent_users(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    async with async_session() as session:
        users = await get_users_received_today(session, limit=40)
    return users


@router.post("/packages/intake")
async def intake_package(body: IntakeRequest, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    track = (body.track_number or "").strip()
    if len(track) < 3:
        raise HTTPException(status_code=400, detail="Трек слишком короткий (минимум 3 символа)")

    description = (body.description or "").strip() or None
    if not description and body.category:
        description = _CATEGORY_LABELS.get(body.category) or body.category

    async with async_session() as session:
        existing = (
            await session.execute(
                text(
                    """
                    SELECT id, status, user_id
                    FROM packages
                    WHERE track_number = :t
                    LIMIT 1
                    """
                ),
                {"t": track},
            )
        ).first()

    if existing:
        status = (existing[1] or "").strip().upper()
        if status != "AWAITING_IU":
            raise HTTPException(
                status_code=409,
                detail=f"Трек уже в базе со статусом {status}",
            )
        result = await promote_awaiting_package_to_iu_stock(
            track_number=track,
            user_id=int(body.user_id),
            description=description,
        )
        action = "promoted"
    else:
        result = await admin_add_package_to_user(
            user_id=int(body.user_id),
            track_number=track,
            description=description,
        )
        action = "created"

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось сохранить посылку")

    owner = None
    async with async_session() as session:
        urow = (
            await session.execute(
                text("SELECT user_id, full_name, phone, pvz_id, user_code FROM users WHERE user_id = :uid"),
                {"uid": int(body.user_id)},
            )
        ).first()
        if urow:
            owner = _user_payload(urow)

    return {
        "ok": True,
        "action": action,
        "package_id": result.get("package_id"),
        "box_id": result.get("box_id"),
        "status": "IU_STOCK",
        "track_number": track,
        "user": owner,
    }


@router.post("/packages/intake/finish")
async def intake_finish(body: IntakeFinishRequest, user: TelegramUser = Depends(get_current_user)):
    """Скан закрыт сразу. Карточки уходят следом, кнопка не ждёт Telegram."""
    _require_admin(user)
    from services.parcel_widget import deliver_iu_batch, plan_iu_batch

    if not body.package_ids:
        raise HTTPException(status_code=400, detail="Нет отсканированных посылок")
    groups, packages = await plan_iu_batch(body.package_ids)
    if not packages:
        raise HTTPException(status_code=400, detail="Нет посылок со статусом приёмки в Иу")
    task = asyncio.create_task(deliver_iu_batch(groups))
    _intake_sends.add(task)
    task.add_done_callback(_intake_sends.discard)
    logger.info(
        "admin %s finish intake users=%s packages=%s",
        user.id,
        len(groups),
        packages,
    )
    return {"ok": True, "users": len(groups), "packages": packages}


@router.get("/packages/search")
async def search_packages(
    q: str = Query(..., min_length=2),
    user: TelegramUser = Depends(get_current_user),
):
    """Поиск по треку (в том числе опечатки / кириллица)."""
    _require_admin(user)
    term = q.strip()
    like = f"%{term}%"
    async with async_session() as session:
        rows = (
            await session.execute(
                text(
                    """
                    SELECT
                        p.id, p.track_number, p.status, p.description, p.created_at,
                        p.weight, p.pvz_id, b.box_code, p.user_id,
                        u.full_name, u.phone, u.user_code
                    FROM packages p
                    LEFT JOIN boxes b ON b.id = p.box_id
                    LEFT JOIN users u ON u.user_id = p.user_id
                    WHERE p.track_number ILIKE :q
                    ORDER BY p.created_at DESC NULLS LAST, p.id DESC
                    LIMIT 20
                    """
                ),
                {"q": like},
            )
        ).fetchall()

    out = []
    for row in rows:
        pkg = _pkg_payload(row)
        pkg["owner"] = {
            "user_id": _int_or_none(row[8]),
            "full_name": row[9] if len(row) > 9 else None,
            "phone": row[10] if len(row) > 10 else None,
            "user_code": row[11] if len(row) > 11 else None,
        } if row[8] else None
        out.append(pkg)
    return out


@router.get("/users/{user_id}")
async def get_admin_user(
    user_id: int,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    async with async_session() as session:
        urow = (
            await session.execute(
                text(
                    """
                    SELECT
                        u.user_id, u.full_name, u.phone, u.username, u.bonus_balance,
                        u.created_at, u.user_code, u.pvz_id, p.name, p.code_prefix
                    FROM users u
                    LEFT JOIN pvz p ON p.id = u.pvz_id
                    WHERE u.user_id = :uid
                    LIMIT 1
                    """
                ),
                {"uid": user_id},
            )
        ).first()
        if not urow:
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        pkg_rows = (
            await session.execute(
                text(
                    """
                    SELECT
                        p.id, p.track_number, p.status, p.description, p.created_at,
                        p.weight, p.pvz_id, b.box_code, p.user_id,
                        p.box_id, b.status
                    FROM packages p
                    LEFT JOIN boxes b ON b.id = p.box_id
                    WHERE p.user_id = :uid
                    ORDER BY p.created_at DESC NULLS LAST, p.id DESC
                    LIMIT 150
                    """
                ),
                {"uid": user_id},
            )
        ).fetchall()

        packages_count = await session.scalar(
            text("SELECT COUNT(*) FROM packages WHERE user_id = :uid"),
            {"uid": user_id},
        ) or 0
        referrals_count = await session.scalar(
            text("SELECT COUNT(*) FROM users WHERE referral_id = :uid"),
            {"uid": user_id},
        ) or 0

        ref_rows = (
            await session.execute(
                text(
                    """
                    SELECT
                        u.user_id,
                        u.full_name,
                        u.phone,
                        u.user_code,
                        COALESCE(SUM(
                            CASE
                                WHEN UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                                     AND COALESCE(p.weight, 0) > 0
                                THEN ROUND((p.weight * 0.05)::numeric, 2)
                                ELSE 0
                            END
                        ), 0) AS total_bonus
                    FROM users u
                    LEFT JOIN packages p ON p.user_id = u.user_id
                    WHERE u.referral_id = :uid
                    GROUP BY u.user_id, u.full_name, u.phone, u.user_code
                    ORDER BY total_bonus DESC, u.user_id DESC
                    LIMIT 40
                    """
                ),
                {"uid": user_id},
            )
        ).fetchall()

    return {
        "user_id": int(urow[0]),
        "full_name": urow[1],
        "phone": urow[2],
        "username": urow[3],
        "bonus_balance": _num(urow[4]),
        "created_at": _iso(urow[5]),
        "user_code": urow[6],
        "pvz_id": int(urow[7]) if urow[7] is not None else None,
        "pvz_name": urow[8],
        "pvz_prefix": urow[9],
        "packages_count": int(packages_count),
        "referrals_count": int(referrals_count),
        "packages": [
            {
                **_pkg_payload(r),
                "box_id": _int_or_none(r[9]) if len(r) > 9 else None,
                "box_status": (r[10] or "").strip() if len(r) > 10 and r[10] else None,
            }
            for r in pkg_rows
        ],
        "referrals": [
            {
                "user_id": int(r[0]),
                "full_name": r[1],
                "phone": r[2],
                "user_code": r[3],
                "bonus_kg": _num(r[4]),
            }
            for r in ref_rows
        ],
    }


@router.patch("/packages/{package_id}/track")
async def edit_package_track(
    package_id: int,
    body: TrackEditRequest,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    result = await update_package_track_number(package_id, body.track_number)
    if not result.get("success"):
        code = 409 if result.get("conflict") else 400
        raise HTTPException(status_code=code, detail=result.get("message") or "Не удалось изменить трек")

    logger.info(
        "admin track edit by %s: package %s %s -> %s",
        user.id,
        package_id,
        result.get("old_track"),
        result.get("track_number"),
    )
    return {
        "ok": True,
        "unchanged": bool(result.get("unchanged")),
        "package_id": result.get("package_id"),
        "track_number": result.get("track_number"),
        "old_track": result.get("old_track"),
        "user_id": result.get("user_id"),
        "status": result.get("status"),
    }


@router.patch("/packages/{package_id}/status")
async def edit_package_status(
    package_id: int,
    body: StatusEditRequest,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    result = await update_package_status(package_id, body.status)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось сменить статус")

    logger.info(
        "admin status edit by %s: package %s %s -> %s",
        user.id,
        package_id,
        result.get("old_status"),
        result.get("status"),
    )
    return {
        "ok": True,
        "unchanged": bool(result.get("unchanged")),
        "package_id": result.get("package_id"),
        "track_number": result.get("track_number"),
        "user_id": result.get("user_id"),
        "status": result.get("status"),
        "old_status": result.get("old_status"),
    }


@router.get("/pvz")
async def admin_pvz_list(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    return await boxes_svc.list_pvz()


@router.get("/boxes")
async def admin_boxes_list(
    status: str = Query("OPEN"),
    pvz_id: Optional[int] = Query(None),
    q: Optional[str] = Query(None),
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    return await boxes_svc.list_boxes(status=status, pvz_id=pvz_id, q=q)


@router.get("/boxes/{box_id}")
async def admin_box_get(box_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    box = await boxes_svc.get_box(box_id)
    if not box:
        raise HTTPException(status_code=404, detail="Бокс не найден")
    return box


@router.post("/boxes/open")
async def admin_box_open(body: BoxOpenRequest, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    result = await boxes_svc.open_box_for_pvz(body.pvz_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось открыть бокс")
    logger.info("admin %s open box pvz=%s", user.id, body.pvz_id)
    return result


@router.post("/boxes/{box_id}/close")
async def admin_box_close(box_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    result = await boxes_svc.close_box(box_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось закрыть бокс")
    logger.info("admin %s close box %s", user.id, box_id)
    return result


@router.post("/boxes/{box_id}/dispatch")
async def admin_box_dispatch(box_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    result = await boxes_svc.dispatch_box(box_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось отгрузить бокс")
    logger.info("admin %s dispatch box %s", user.id, box_id)
    return result
