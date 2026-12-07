"""
API: профиль пользователя, регистрация, настройки.
DB column: users.phone  (NOT phone_number — that's the bot-side dict key alias)
"""
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

import re
import sys
import os
import uuid
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.db import async_session
from sqlalchemy import text
from webapp.auth import TelegramUser, get_current_user
from services.user_code import assign_user_code, ensure_user_code_matches_pvz
from services.admin_access import is_bot_admin
from services.user_visits import record_visit
from services.pvz_presence import door_payload, ensure_pvz_presence
from services.face_id import ensure_face_column, face_for

router = APIRouter(prefix="/user", tags=["user"])

AVATAR_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "media", "avatars")
MAX_AVATAR_BYTES = 2 * 1024 * 1024
_AVATAR_NAME = re.compile(r"^[a-f0-9]{32}\.(jpg|png|webp)$")
_avatar_ready = False


def _is_registered(full_name, phone, pvz_id) -> bool:
    return bool(full_name and phone and pvz_id)


def _valid_phone(phone: str) -> bool:
    compact = "".join(ch for ch in phone if ch.isdigit())
    return 7 <= len(compact) <= 15


def _avatar_kind(data: bytes) -> Optional[str]:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    return None


async def _ensure_avatar_column() -> None:
    global _avatar_ready
    if _avatar_ready:
        return
    async with async_session() as session:
        await session.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar VARCHAR(80)"
        ))
        await session.commit()
    _avatar_ready = True


async def _require_active_pvz(session, pvz_id: int) -> None:
    row = (
        await session.execute(
            text("SELECT id FROM pvz WHERE id = :id AND COALESCE(is_active, TRUE)"),
            {"id": int(pvz_id)},
        )
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=400, detail="ПВЗ недоступен")


# ---------- Схемы ----------

class PvzDoor(BaseModel):
    presence: str
    until: Optional[str] = None
    contact_username: Optional[str] = None
    contact_telegram_id: Optional[int] = None
    name: Optional[str] = None


class UserProfile(BaseModel):
    user_id: int
    full_name: Optional[str]
    phone_number: Optional[str]
    username: Optional[str]
    language: Optional[str]
    pvz_id: Optional[int]
    pvz_name: Optional[str]
    pvz_address: Optional[str]
    bonus_balance: float
    is_registered: bool
    referral_count: int = 0
    packages_count: int = 0
    user_code: Optional[str] = None
    avatar: Optional[str] = None
    face_id: int = 0
    is_admin: bool = False
    pvz_door: Optional[PvzDoor] = None


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None   # frontend sends this; we map → DB col "phone"
    pvz_id: Optional[int] = None
    language: Optional[str] = None


class RegisterRequest(BaseModel):
    full_name: str
    phone_number: str
    pvz_id: int
    language: str = "ru"


class PvzItem(BaseModel):
    id: int
    name: str
    address: Optional[str]
    city: Optional[str]
    door: Optional[PvzDoor] = None


def _door_model(presence, until, username, telegram_id, code_prefix=None, place_name=None) -> PvzDoor:
    return PvzDoor(**door_payload(
        presence, until, username, telegram_id,
        code_prefix=code_prefix, place_name=place_name,
    ))


# ---------- Endpoints ----------

@router.get("/profile", response_model=UserProfile)
async def get_profile(user: TelegramUser = Depends(get_current_user)):
    await record_visit(user.id, "miniapp")
    await ensure_pvz_presence()
    await _ensure_avatar_column()
    async with async_session() as session:
        await ensure_face_column(session)
        # NOTE: DB column is "phone", NOT "phone_number"
        row = (await session.execute(
            text("""
                SELECT u.user_id, u.full_name, u.phone, u.username,
                       u.language, u.pvz_id, u.bonus_balance, u.user_code, u.avatar,
                       u.face_id,
                       p.name    AS pvz_name,
                       p.address AS pvz_address,
                       p.code_prefix AS pvz_code_prefix,
                       p.presence AS pvz_presence,
                       p.presence_until AS pvz_presence_until,
                       p.contact_username AS pvz_contact_username,
                       p.contact_telegram_id AS pvz_contact_telegram_id
                FROM users u
                LEFT JOIN pvz p ON p.id = u.pvz_id
                WHERE u.user_id = :uid
            """),
            {"uid": user.id}
        )).fetchone()

        referral_count = 0
        packages_count = 0
        face_id = 0
        if row:
            face_id = await face_for(session, user.id)
            await session.commit()
            referral_count = (await session.execute(
                text("SELECT COUNT(*) FROM users WHERE referral_id = :uid"),
                {"uid": user.id}
            )).scalar() or 0

            packages_count = (await session.execute(
                text("SELECT COUNT(*) FROM packages WHERE user_id = :uid"),
                {"uid": user.id}
            )).scalar() or 0

    if not row:
        return UserProfile(
            user_id=user.id,
            full_name=None,
            phone_number=None,
            username=user.username,
            language="ru",
            pvz_id=None,
            pvz_name=None,
            pvz_address=None,
            bonus_balance=0.0,
            is_registered=False,
            referral_count=0,
            packages_count=0,
            user_code=None,
            face_id=0,
            is_admin=is_bot_admin(user),
            pvz_door=None,
        )

    door = None
    if row.pvz_id:
        door = _door_model(
            row.pvz_presence,
            row.pvz_presence_until,
            row.pvz_contact_username,
            row.pvz_contact_telegram_id,
            row.pvz_code_prefix,
            row.pvz_name,
        )

    return UserProfile(
        user_id=row.user_id,
        full_name=row.full_name,
        phone_number=row.phone,
        username=row.username,
        language=row.language,
        pvz_id=row.pvz_id,
        pvz_name=row.pvz_name,
        pvz_address=row.pvz_address,
        bonus_balance=float(row.bonus_balance or 0),
        is_registered=_is_registered(row.full_name, row.phone, row.pvz_id),
        referral_count=int(referral_count),
        packages_count=int(packages_count),
        user_code=row.user_code,
        avatar=row.avatar,
        face_id=int(face_id),
        is_admin=is_bot_admin(user),
        pvz_door=door,
    )


@router.post("/avatar")
async def upload_avatar(file: UploadFile = File(...), user: TelegramUser = Depends(get_current_user)):
    await _ensure_avatar_column()
    data = await file.read()
    kind = _avatar_kind(data)
    if kind is None:
        raise HTTPException(status_code=400, detail="Можно загружать только jpg, png или webp")
    if len(data) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=400, detail="Файл слишком большой (макс. 2 МБ)")

    os.makedirs(AVATAR_DIR, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{kind}"
    async with async_session() as session:
        old = (await session.execute(
            text("SELECT avatar FROM users WHERE user_id = :uid"),
            {"uid": user.id},
        )).scalar()
        if old is None and (await session.execute(
            text("SELECT 1 FROM users WHERE user_id = :uid"),
            {"uid": user.id},
        )).scalar() is None:
            raise HTTPException(status_code=404, detail="Профиль не найден")
        with open(os.path.join(AVATAR_DIR, name), "wb") as handle:
            handle.write(data)
        await session.execute(
            text("UPDATE users SET avatar = :name WHERE user_id = :uid"),
            {"name": name, "uid": user.id},
        )
        await session.commit()

    if old and _AVATAR_NAME.fullmatch(str(old)):
        old_path = os.path.join(AVATAR_DIR, old)
        if os.path.isfile(old_path):
            try:
                os.remove(old_path)
            except OSError:
                pass
    return {"avatar": name}


@router.get("/avatar/{name}")
async def get_avatar(name: str):
    if not _AVATAR_NAME.fullmatch(name):
        raise HTTPException(status_code=400, detail="Bad name")
    path = os.path.join(AVATAR_DIR, name)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(path)


@router.post("/register")
async def register_user(body: RegisterRequest, user: TelegramUser = Depends(get_current_user)):
    full_name = (body.full_name or "").strip()
    phone = (body.phone_number or "").strip()
    language = body.language if body.language in ("ru", "tj", "uz") else "ru"
    if len(full_name) < 3:
        raise HTTPException(status_code=400, detail="Укажите имя")
    if not _valid_phone(phone):
        raise HTTPException(status_code=400, detail="Некорректный телефон")

    from services.banned_users import BAN_MESSAGE, is_phone_banned, is_user_banned
    if await is_user_banned(user.id) or await is_phone_banned(phone):
        raise HTTPException(status_code=403, detail=BAN_MESSAGE)

    async with async_session() as session:
        await _require_active_pvz(session, body.pvz_id)
        existing = (await session.execute(
            text("SELECT user_id, full_name, phone, pvz_id FROM users WHERE user_id = :uid"),
            {"uid": user.id}
        )).fetchone()

        if existing and _is_registered(existing.full_name, existing.phone, existing.pvz_id):
            return {"ok": True}

        if existing:
            await session.execute(
                text("""
                    UPDATE users
                    SET full_name=:fn, phone=:ph, username=COALESCE(:uname, username),
                        pvz_id=:pvz, language=:lang, cargo_category='cargo_less'
                    WHERE user_id=:uid
                """),
                {"fn": full_name, "ph": phone, "uname": user.username,
                 "pvz": body.pvz_id, "lang": language, "uid": user.id}
            )
        else:
            await session.execute(
                text("""
                    INSERT INTO users (user_id, username, full_name, phone,
                                       pvz_id, language, cargo_category, bonus_balance)
                    VALUES (:uid, :uname, :fn, :ph, :pvz, :lang, 'cargo_less', 0)
                """),
                {"uid": user.id, "uname": user.username,
                 "fn": full_name, "ph": phone,
                 "pvz": body.pvz_id, "lang": language}
            )
        await session.commit()
        await face_for(session, user.id)
        await session.commit()

    # Генерируем или выравниваем user_code под выбранный ПВЗ.
    await assign_user_code(user.id)
    await ensure_user_code_matches_pvz(user.id)

    return {"ok": True}


@router.patch("/profile")
async def update_profile(body: UpdateProfileRequest, user: TelegramUser = Depends(get_current_user)):
    # Map frontend field names → actual DB column names
    FIELD_MAP = {
        "full_name":    "full_name",
        "phone_number": "phone",       # frontend sends phone_number, DB col is phone
        "pvz_id":       "pvz_id",
        "language":     "language",
    }

    db_updates: dict = {}
    if body.full_name    is not None: db_updates["full_name"] = body.full_name
    if body.phone_number is not None: db_updates["phone"]     = body.phone_number
    if body.pvz_id       is not None: db_updates["pvz_id"]    = body.pvz_id
    if body.language     is not None: db_updates["language"]  = body.language

    if not db_updates:
        return {"ok": True}

    set_clause = ", ".join(f"{col}=:{col}" for col in db_updates)
    db_updates["uid"] = user.id

    async with async_session() as session:
        if body.pvz_id is not None:
            await _require_active_pvz(session, body.pvz_id)
        await session.execute(
            text(f"UPDATE users SET {set_clause} WHERE user_id=:uid"),
            db_updates
        )
        await session.commit()

    user_code = None
    if body.pvz_id is not None:
        user_code = await ensure_user_code_matches_pvz(user.id)

    return {"ok": True, "user_code": user_code}


@router.get("/pvz", response_model=list[PvzItem])
async def list_pvz(user: TelegramUser = Depends(get_current_user)):
    await ensure_pvz_presence()
    async with async_session() as session:
        rows = (await session.execute(
            text(
                """
                SELECT id, name, address, city, code_prefix,
                       presence, presence_until,
                       contact_username, contact_telegram_id
                FROM pvz
                WHERE COALESCE(is_active, TRUE)
                ORDER BY id
                """
            )
        )).fetchall()

    return [
        PvzItem(
            id=r.id,
            name=r.name,
            address=r.address,
            city=r.city,
            door=_door_model(
                r.presence, r.presence_until, r.contact_username, r.contact_telegram_id,
                r.code_prefix, r.name,
            ),
        )
        for r in rows
    ]


@router.get("/loyalty")
async def get_loyalty(user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        issued_count = (await session.execute(
            text("SELECT COUNT(*) FROM packages WHERE user_id=:uid AND status='ISSUED'"),
            {"uid": user.id}
        )).scalar() or 0

    if issued_count >= 20:
        level, title, next_at = 3, "Платиновый", None
        perks = ["Скидка 15% на доп. услуги", "Приоритетная поддержка", "Бесплатная страховка 1 раз/мес"]
    elif issued_count >= 10:
        level, title, next_at = 2, "Золотой", 20
        perks = ["Скидка 10% на доп. услуги", "Уведомления первым"]
    elif issued_count >= 5:
        level, title, next_at = 1, "Серебряный", 10
        perks = ["Скидка 5% на доп. услуги"]
    else:
        level, title, next_at = 0, "Базовый", 5
        perks = ["Накапливай посылки и повышай уровень!"]

    return {
        "level": level,
        "title": title,
        "issued_count": issued_count,
        "next_level_at": next_at,
        "perks": perks,
    }
