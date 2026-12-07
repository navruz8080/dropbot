"""
API: посылки (треки) — список, добавить, редактировать, история.
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from datetime import datetime, timezone

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.db import async_session
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from webapp.auth import TelegramUser, get_current_user
from services.packages_service import user_delete_own_package, user_update_own_track
from services.pvz_presence import effective_presence, ensure_pvz_presence, office_label

router = APIRouter(prefix="/packages", tags=["packages"])

# Активные (не выданы / не отменены). Выданные — только в /history
ACTIVE_STATUSES = (
    "AWAITING_IU", "IU_STOCK", "IN_TRANSIT", "AT_PVZ", "READY_FOR_PICKUP",
    "PENDING", "IN_STOCK", "PROBLEM",
)
HISTORY_STATUSES = ("ISSUED", "CANCELED")

# filter=… для GET /active — один статус на фильтр (как в боте)
STATUS_FILTER_MAP = {
    "awaiting_iu": ("AWAITING_IU",),
    "iu_stock": ("IU_STOCK",),
    "in_transit": ("IN_TRANSIT",),
    "at_pvz": ("AT_PVZ",),
    "ready_for_pickup": ("READY_FOR_PICKUP",),
    "problem": ("PROBLEM",),
    "pending": ("PENDING",),
    "in_stock": ("IN_STOCK",),
}

STATUS_LABELS = {
    "AWAITING_IU":      "⏳ Ждём в Китае",
    "IU_STOCK":         "📦 Принят в Китае",
    "IN_TRANSIT":       "✈️ Едет из Китая",
    "AT_PVZ":           "📦 Сортируем",
    "READY_FOR_PICKUP": "🎉 Готово к выдаче",
    "ISSUED":           "🎁 Выдан клиенту",
    "PENDING":          "⏳ Ожидает отправки",
    "CANCELED":         "❌ Отменён",
    "IN_STOCK":         "📦 На складе",
    "PROBLEM":          "⚠️ Проблема",
}

STATUS_COLORS = {
    "AWAITING_IU":      "#8B5CF6",
    "IU_STOCK":         "#6366F1",
    "IN_TRANSIT":       "#F59E0B",
    "AT_PVZ":           "#3B82F6",
    "READY_FOR_PICKUP": "#10B981",
    "ISSUED":           "#6B7280",
    "PENDING":          "#9CA3AF",
    "CANCELED":         "#EF4444",
    "IN_STOCK":         "#3B82F6",
    "PROBLEM":          "#EF4444",
}


class PackageItem(BaseModel):
    id: int
    track_number: str
    description: Optional[str]
    custom_label: Optional[str]
    status: str
    status_label: str
    status_color: str
    pvz_name: Optional[str]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    box_code: Optional[str] = None
    pvz_presence: Optional[str] = None
    pvz_presence_until: Optional[datetime] = None
    pvz_contact_username: Optional[str] = None
    pvz_contact_telegram_id: Optional[int] = None
    pvz_door_name: Optional[str] = None


PKG_SELECT = """
    SELECT p.id, p.track_number, p.description, p.status,
           p.created_at, p.updated_at,
           pvz.name as pvz_name,
           COALESCE(p.custom_label, NULL) as custom_label,
           b.box_code as box_code,
           pvz.code_prefix as pvz_code_prefix,
           pvz.presence as pvz_presence,
           pvz.presence_until as pvz_presence_until,
           pvz.contact_username as pvz_contact_username,
           pvz.contact_telegram_id as pvz_contact_telegram_id
    FROM packages p
    LEFT JOIN pvz ON pvz.id = p.pvz_id
    LEFT JOIN boxes b ON b.id = p.box_id
"""


class AddPackageRequest(BaseModel):
    track_number: str
    description: Optional[str] = None


class EditTrackRequest(BaseModel):
    new_track_number: str


class LabelRequest(BaseModel):
    label: str


@router.get("/active", response_model=list[PackageItem])
async def get_active(
    status: Optional[str] = Query(
        None,
        description="Фильтр по статусу (ключ из STATUS_FILTER_MAP). Не используйте имя filter — в query оно конфликтует.",
    ),
    user: TelegramUser = Depends(get_current_user),
):
    await ensure_pvz_presence()
    # Параметр называется `status`, не `filter`: иначе Starlette/OpenAPI часто не передаёт query `filter`.
    status_filter = STATUS_FILTER_MAP.get(status, ACTIVE_STATUSES)

    placeholders = ", ".join(f":s{i}" for i in range(len(status_filter)))
    params = {"uid": user.id}
    for i, s in enumerate(status_filter):
        params[f"s{i}"] = s

    async with async_session() as session:
        rows = await session.execute(
            text(f"""
                {PKG_SELECT}
                WHERE p.user_id = :uid AND p.status IN ({placeholders})
                ORDER BY p.updated_at DESC NULLS LAST, p.id DESC
            """),
            params
        )
        rows = rows.fetchall()

    return [_pkg_to_model(r) for r in rows]


@router.get("/history", response_model=list[PackageItem])
async def get_history(
    period: Optional[str] = Query(None),
    user: TelegramUser = Depends(get_current_user)
):
    await ensure_pvz_presence()
    period_filter = ""
    params = {"uid": user.id}

    if period == "7d":
        period_filter = "AND p.updated_at >= NOW() - INTERVAL '7 days'"
    elif period == "30d":
        period_filter = "AND p.updated_at >= NOW() - INTERVAL '30 days'"
    elif period == "90d":
        period_filter = "AND p.updated_at >= NOW() - INTERVAL '90 days'"

    async with async_session() as session:
        rows = await session.execute(
            text(f"""
                {PKG_SELECT}
                WHERE p.user_id = :uid AND p.status IN ('ISSUED', 'CANCELED') {period_filter}
                ORDER BY p.updated_at DESC NULLS LAST, p.id DESC
            """),
            params
        )
        rows = rows.fetchall()

    return [_pkg_to_model(r) for r in rows]


@router.get("/search", response_model=list[PackageItem])
async def search_packages(
    q: str = Query(..., min_length=2),
    user: TelegramUser = Depends(get_current_user)
):
    await ensure_pvz_presence()
    async with async_session() as session:
        rows = await session.execute(
            text(f"""
                {PKG_SELECT}
                WHERE p.user_id = :uid AND (
                    p.track_number ILIKE :q OR
                    p.description ILIKE :q OR
                    p.custom_label ILIKE :q
                )
                ORDER BY p.updated_at DESC NULLS LAST, p.id DESC
                LIMIT 30
            """),
            {"uid": user.id, "q": f"%{q}%"}
        )
        rows = rows.fetchall()

    return [_pkg_to_model(r) for r in rows]


@router.post("/add")
async def add_package(body: AddPackageRequest, user: TelegramUser = Depends(get_current_user)):
    track = (body.track_number or "").strip()
    if len(track) < 3:
        raise HTTPException(status_code=400, detail="Трек слишком короткий. Минимум 3 символа.")

    async with async_session() as session:
        existing = await session.execute(
            text("SELECT id FROM packages WHERE track_number = :t"),
            {"t": track},
        )
        if existing.fetchone():
            raise HTTPException(status_code=409, detail="Track already exists")

        pvz_id = (
            await session.execute(
                text("SELECT pvz_id FROM users WHERE user_id = :uid"),
                {"uid": user.id},
            )
        ).scalar()

        try:
            await session.execute(
                text("""
                    INSERT INTO packages (track_number, user_id, description, pvz_id, status, created_at, updated_at)
                    VALUES (:t, :uid, :desc, :pvz, 'AWAITING_IU', NOW(), NOW())
                """),
                {"t": track, "uid": user.id, "desc": body.description, "pvz": pvz_id},
            )
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(
                status_code=409,
                detail="Этот трек уже есть в системе. Проверьте дубликат или введите другой номер.",
            )

    return {"ok": True}


@router.patch("/{package_id}/label")
async def set_label(package_id: int, body: LabelRequest, user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        await session.execute(
            text("UPDATE packages SET custom_label=:lbl WHERE id=:id AND user_id=:uid"),
            {"lbl": body.label, "id": package_id, "uid": user.id}
        )
        await session.commit()
    return {"ok": True}


def _user_package_http(result: dict) -> dict:
    if result.get("success"):
        return {"ok": True, "track_number": result.get("track")}
    err = result.get("error") or "error"
    status = {"not_found": 404, "locked": 400, "too_short": 400, "conflict": 409}.get(err, 500)
    raise HTTPException(
        status_code=status,
        detail={"code": err, "message": result.get("message") or "Ошибка"},
    )


@router.patch("/{package_id}/track")
async def edit_track(package_id: int, body: EditTrackRequest, user: TelegramUser = Depends(get_current_user)):
    result = await user_update_own_track(user.id, package_id, body.new_track_number)
    return _user_package_http(result)


@router.delete("/{package_id}")
async def delete_package(package_id: int, user: TelegramUser = Depends(get_current_user)):
    result = await user_delete_own_package(user.id, package_id)
    return _user_package_http(result)


@router.get("/{package_id}", response_model=PackageItem)
async def get_package(package_id: int, user: TelegramUser = Depends(get_current_user)):
    await ensure_pvz_presence()
    async with async_session() as session:
        row = await session.execute(
            text(f"""
                {PKG_SELECT}
                WHERE p.id = :pid AND p.user_id = :uid
            """),
            {"pid": package_id, "uid": user.id}
        )
        row = row.fetchone()
    if not row:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Package not found")
    return _pkg_to_model(row)


@router.get("/{package_id}/history")
async def get_package_history(package_id: int, user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        rows = await session.execute(
            text("""
                SELECT ph.status, ph.timestamp
                FROM package_history ph
                JOIN packages p ON p.id = ph.package_id
                WHERE ph.package_id = :pid AND p.user_id = :uid
                ORDER BY ph.timestamp ASC
            """),
            {"pid": package_id, "uid": user.id}
        )
        rows = rows.fetchall()

    return [
        {
            "status": r.status,
            "status_label": STATUS_LABELS.get(r.status, r.status),
            "status_color": STATUS_COLORS.get(r.status, "#6B7280"),
            "date": r.timestamp.isoformat() if r.timestamp else None,
        }
        for r in rows
    ]


def _pkg_to_model(r) -> PackageItem:
    raw_presence = getattr(r, "pvz_presence", None)
    presence = None
    until = None
    if raw_presence is not None or r.pvz_name:
        presence, until = effective_presence(
            raw_presence,
            getattr(r, "pvz_presence_until", None),
            datetime.now(timezone.utc),
        )
    contact_id = getattr(r, "pvz_contact_telegram_id", None)
    return PackageItem(
        id=r.id,
        track_number=r.track_number,
        description=r.description,
        custom_label=r.custom_label,
        status=r.status,
        status_label=STATUS_LABELS.get(r.status, r.status),
        status_color=STATUS_COLORS.get(r.status, "#6B7280"),
        pvz_name=r.pvz_name,
        created_at=r.created_at,
        updated_at=r.updated_at,
        box_code=getattr(r, "box_code", None),
        pvz_presence=presence,
        pvz_presence_until=until,
        pvz_contact_username=getattr(r, "pvz_contact_username", None),
        pvz_contact_telegram_id=int(contact_id) if contact_id else None,
        pvz_door_name=office_label(getattr(r, "pvz_code_prefix", None), r.pvz_name) if presence else None,
    )
