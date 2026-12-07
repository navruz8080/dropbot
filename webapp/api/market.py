"""
API: маркет — объявления пользователей.

Жизненный цикл объявления:
  pending  → создано пользователем, ждёт модерации (в витрине НЕ видно);
  approved → одобрено админом, видно всем в витрине;
  rejected → отклонено админом (видно только владельцу/админу).

Фото хранятся файлами в webapp/media/market и отдаются через GET /market/media/{name}
(проходит через тот же /api-прокси, что и остальные запросы фронта).
"""
import json
import os
import re
import sys
import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Header, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, field_validator
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.db import async_session
from sqlalchemy import text
from webapp.auth import TelegramUser, get_current_user
from webapp.auth import BOT_TOKEN

TELEGRAM_API_BASE = (os.getenv("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")

try:
    from services.admin_access import is_bot_admin, _ADMINS
    from services.market_admin_notify import notify_admins_market_listing
except Exception:  # pragma: no cover — на случай иного окружения
    _ADMINS = set()

    def is_bot_admin(user) -> bool:  # type: ignore
        return False

    async def notify_admins_market_listing(listing_id: int, title: str, seller: str) -> None:  # type: ignore
        return

router = APIRouter(prefix="/market", tags=["market"])

SYNC_KEY = os.getenv("MARKET_SYNC_KEY", "")

# --- Хранилище фото ---------------------------------------------------------
MEDIA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "media", "market")
os.makedirs(MEDIA_DIR, exist_ok=True)

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_PHOTO_BYTES = 8 * 1024 * 1024  # 8 МБ
MAX_PHOTOS = 6

CATEGORIES = {
    "electronics": "Электроника",
    "clothes": "Одежда и обувь",
    "home": "Для дома",
    "kids": "Детям",
    "beauty": "Красота и здоровье",
    "auto": "Авто",
    "other": "Другое",
}

CITIES = ("khujand", "spitamen")
CONDITIONS = ("new", "used")


# --- Схемы ------------------------------------------------------------------
class ListingItem(BaseModel):
    id: int
    user_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    price: Optional[float] = None
    currency: str = "TJS"
    category: Optional[str] = None
    category_label: Optional[str] = None
    contact: Optional[str] = None
    photos: list[str] = []
    status: str
    reject_reason: Optional[str] = None
    seller_name: Optional[str] = None
    seller_username: Optional[str] = None
    is_owner: bool = False
    favorited: bool = False
    seller_count: int = 0
    seller_rating: Optional[float] = None
    seller_rating_count: int = 0
    city: Optional[str] = None
    condition: Optional[str] = None
    created_at: Optional[datetime] = None


class CreateListingRequest(BaseModel):
    title: str
    description: Optional[str] = None
    price: Optional[float] = None
    currency: str = "TJS"
    category: Optional[str] = None
    contact: Optional[str] = None
    photos: list[str] = []
    city: Optional[str] = None
    condition: Optional[str] = None

    @field_validator("title")
    @classmethod
    def _title_len(cls, v: str) -> str:
        v = (v or "").strip()
        if len(v) < 2:
            raise ValueError("Слишком короткое название")
        if len(v) > 140:
            raise ValueError("Название слишком длинное (макс. 140)")
        return v


class RejectRequest(BaseModel):
    reason: Optional[str] = None


class ContactSellerRequest(BaseModel):
    message: Optional[str] = None


class SellerReviewItem(BaseModel):
    id: int
    author_name: str = ""
    rating: int
    body: Optional[str] = None
    created_at: Optional[datetime] = None
    is_mine: bool = False


class SellerReviewRequest(BaseModel):
    rating: int
    body: Optional[str] = None


class SellerProfile(BaseModel):
    user_id: int
    display_name: str
    username: Optional[str] = None
    city: Optional[str] = None
    listings_count: int
    sold_count: int = 0
    member_since: Optional[datetime] = None
    is_self: bool = False
    rating_avg: Optional[float] = None
    rating_count: int = 0
    rating_counts: list[int] = []
    reviews: list[SellerReviewItem] = []
    listings: list[ListingItem] = []
    sold_listings: list[ListingItem] = []


# --- Хелперы ----------------------------------------------------------------
def _row_to_item(r, *, current_user_id: int) -> ListingItem:
    try:
        photos = json.loads(r.photos) if r.photos else []
        if not isinstance(photos, list):
            photos = []
    except (ValueError, TypeError):
        photos = []

    return ListingItem(
        id=r.id,
        user_id=r.user_id,
        title=r.title,
        price=float(r.price) if r.price is not None else None,
        currency=r.currency or "TJS",
        category=r.category,
        category_label=CATEGORIES.get(r.category, r.category),
        contact=r.contact,
        photos=photos,
        status=r.status,
        reject_reason=getattr(r, "reject_reason", None),
        seller_name=getattr(r, "seller_name", None),
        seller_username=getattr(r, "seller_username", None),
        is_owner=(r.user_id == current_user_id),
        favorited=bool(getattr(r, "favorited", False)),
        seller_count=int(getattr(r, "seller_count", 0) or 0),
        seller_rating=_rating_or_none(getattr(r, "seller_rating", None)),
        seller_rating_count=int(getattr(r, "seller_rating_count", 0) or 0),
        city=getattr(r, "city", None) or None,
        condition=getattr(r, "condition", None) or None,
        description=_description_without_city(r.description),
        created_at=r.created_at,
    )


LISTING_FROM = """
                SELECT m.*,
                       COALESCE(u.full_name, u.username) AS seller_name,
                       u.username AS seller_username,
                       EXISTS (
                         SELECT 1 FROM market_favorites f
                         WHERE f.listing_id = m.id AND f.user_id = :viewer
                       ) AS favorited,
                       (
                         SELECT COUNT(*) FROM market_listings c
                         WHERE c.user_id = m.user_id AND c.status = 'approved'
                       ) AS seller_count,
                       (
                         SELECT ROUND(AVG(sr.rating)::numeric, 1)
                         FROM market_seller_reviews sr
                         WHERE sr.seller_id = m.user_id
                       ) AS seller_rating,
                       (
                         SELECT COUNT(*) FROM market_seller_reviews sr
                         WHERE sr.seller_id = m.user_id
                       ) AS seller_rating_count
                FROM market_listings m
                LEFT JOIN users u ON u.user_id = m.user_id
"""


def city_from_code(code: str | None) -> str | None:
    compact = "".join((code or "").upper().split())
    if compact.startswith("KH"):
        return "khujand"
    if compact.startswith("SP"):
        return "spitamen"
    return None


def normalize_city(raw: str | None) -> str | None:
    s = (raw or "").strip().lower().replace("ё", "е")
    if s in {"khujand", "kh", "худжанд", "хучанд", "хуҷанд"}:
        return "khujand"
    if s in {"spitamen", "sp", "спитамен"}:
        return "spitamen"
    return None


def _description_without_city(raw: str | None) -> str | None:
    text_value = (raw or "").strip()
    if not text_value:
        return None
    lines = [ln for ln in text_value.splitlines() if not re.match(r"^\s*город\s*:", ln, re.I)]
    cleaned = "\n".join(lines).strip()
    return cleaned or None


def _listing_fields(body: CreateListingRequest, user_code: str | None) -> dict:
    if body.category not in CATEGORIES:
        raise HTTPException(status_code=400, detail="Выберите категорию")
    if body.condition not in CONDITIONS:
        raise HTTPException(status_code=400, detail="Укажите состояние")
    if body.price is not None and body.price < 0:
        raise HTTPException(status_code=400, detail="Цена не может быть отрицательной")
    city = city_from_code(user_code) or normalize_city(body.city)
    if city not in CITIES:
        raise HTTPException(status_code=400, detail="Выберите город")
    price = None if body.price is None or body.price == 0 else body.price
    return {
        "title": body.title.strip(),
        "descr": _description_without_city(body.description),
        "price": price,
        "currency": (body.currency or "TJS")[:8],
        "cat": body.category,
        "condition": body.condition,
        "city": city,
    }


async def _seller_code(user_id: int) -> str | None:
    async with async_session() as session:
        return await session.scalar(
            text("SELECT user_code FROM users WHERE user_id = :uid"),
            {"uid": user_id},
        )


async def _ensure_market_favorites() -> None:
    async with async_session() as session:
        await session.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS market_favorites (
                    user_id BIGINT NOT NULL,
                    listing_id INTEGER NOT NULL REFERENCES market_listings(id) ON DELETE CASCADE,
                    created_at TIMESTAMP DEFAULT NOW(),
                    PRIMARY KEY (user_id, listing_id)
                )
                """
            )
        )
        await session.execute(text(
            "ALTER TABLE market_listings ADD COLUMN IF NOT EXISTS city VARCHAR(20)"
        ))
        await session.execute(text(
            "ALTER TABLE market_listings ADD COLUMN IF NOT EXISTS condition VARCHAR(16)"
        ))
        await session.execute(text(
            """
            UPDATE market_listings m
            SET city = CASE
                WHEN regexp_replace(upper(COALESCE(u.user_code, '')), '[[:space:]]', '', 'g') LIKE 'KH%'
                    THEN 'khujand'
                WHEN regexp_replace(upper(COALESCE(u.user_code, '')), '[[:space:]]', '', 'g') LIKE 'SP%'
                    THEN 'spitamen'
                ELSE m.city
            END
            FROM users u
            WHERE m.user_id = u.user_id
              AND COALESCE(m.city, '') = ''
              AND regexp_replace(upper(COALESCE(u.user_code, '')), '[[:space:]]', '', 'g') ~ '^(KH|SP)'
            """
        ))
        await session.execute(text(
            """
            UPDATE market_listings
            SET city = 'khujand'
            WHERE COALESCE(city, '') = ''
              AND description ~* 'город[[:space:]]*:[[:space:]]*(худжанд|хуҷанд|khujand)'
            """
        ))
        await session.execute(text(
            """
            UPDATE market_listings
            SET city = 'spitamen'
            WHERE COALESCE(city, '') = ''
              AND description ~* 'город[[:space:]]*:[[:space:]]*(спитамен|spitamen)'
            """
        ))
        await session.execute(text(
            """
            CREATE TABLE IF NOT EXISTS market_seller_reviews (
                id SERIAL PRIMARY KEY,
                seller_id BIGINT NOT NULL REFERENCES users(user_id),
                author_id BIGINT NOT NULL REFERENCES users(user_id),
                rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
                body TEXT,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW(),
                UNIQUE (seller_id, author_id)
            )
            """
        ))
        await session.execute(text(
            """
            CREATE INDEX IF NOT EXISTS idx_market_seller_reviews_seller
            ON market_seller_reviews(seller_id)
            """
        ))
        await session.commit()


def _rating_or_none(raw) -> float | None:
    if raw is None:
        return None
    return round(float(raw), 1)


def clean_review(rating: int, body: str | None) -> tuple[int, str | None]:
    if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
        raise HTTPException(status_code=400, detail="Оценка от 1 до 5")
    text_value = (body or "").strip()
    if len(text_value) > 500:
        raise HTTPException(status_code=400, detail="Отзыв слишком длинный")
    return rating, text_value or None


def _review_item(row, viewer_id: int) -> SellerReviewItem:
    name = (row.author_name or "").strip()
    return SellerReviewItem(
        id=row.id,
        author_name=name,
        rating=int(row.rating),
        body=(row.body or "").strip() or None,
        created_at=row.created_at,
        is_mine=row.author_id == viewer_id,
    )


def _clean_photos(raw) -> list[str]:
    photos = [p for p in (raw or []) if isinstance(p, str)][:MAX_PHOTOS]
    photos = [p for p in photos if os.path.exists(os.path.join(MEDIA_DIR, os.path.basename(p)))]
    return [os.path.basename(p) for p in photos]


async def _notify_admins_new_listing(listing_id: int, title: str, seller: str) -> None:
    await notify_admins_market_listing(listing_id, title, seller)


def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


# --- Метаданные / роль ------------------------------------------------------
@router.get("/whoami")
async def whoami(user: TelegramUser = Depends(get_current_user)):
    today_count = 0
    async with async_session() as session:
        today_count = int(
            await session.scalar(
                text(
                    """
                    SELECT COUNT(*) FROM market_listings
                    WHERE status = 'approved'
                      AND timezone('Asia/Dushanbe', COALESCE(created_at, NOW())::timestamptz)::date
                          = (timezone('Asia/Dushanbe', now()))::date
                    """
                )
            )
            or 0
        )
        code = await session.scalar(
            text("SELECT user_code FROM users WHERE user_id = :uid"),
            {"uid": user.id},
        )
    city = city_from_code(code)
    return {
        "is_admin": is_bot_admin(user),
        "user_id": user.id,
        "categories": list(CATEGORIES.keys()),
        "today_count": today_count,
        "city": city,
        "city_locked": city is not None,
    }


# --- Фото -------------------------------------------------------------------
@router.post("/upload")
async def upload_photo(file: UploadFile = File(...), user: TelegramUser = Depends(get_current_user)):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail="Можно загружать только изображения (jpg, png, webp, gif)")

    data = await file.read()
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="Файл слишком большой (макс. 8 МБ)")
    if not data:
        raise HTTPException(status_code=400, detail="Пустой файл")

    name = f"{uuid.uuid4().hex}{ext}"
    with open(os.path.join(MEDIA_DIR, name), "wb") as f:
        f.write(data)
    return {"filename": name}


@router.get("/media/{name}")
async def get_media(name: str):
    # Защита от path traversal: разрешаем только базовое имя файла.
    if name != os.path.basename(name) or "/" in name or "\\" in name:
        raise HTTPException(status_code=400, detail="Bad name")
    path = os.path.join(MEDIA_DIR, name)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(path)


# --- Публичный профиль продавца ---------------------------------------------
async def _seller_stats(session, user_id: int) -> tuple[float | None, int, list[int]]:
    row = (await session.execute(
        text(
            """
            SELECT
              COUNT(*) AS n,
              ROUND(AVG(rating)::numeric, 1) AS avg,
              COUNT(*) FILTER (WHERE rating = 1) AS c1,
              COUNT(*) FILTER (WHERE rating = 2) AS c2,
              COUNT(*) FILTER (WHERE rating = 3) AS c3,
              COUNT(*) FILTER (WHERE rating = 4) AS c4,
              COUNT(*) FILTER (WHERE rating = 5) AS c5
            FROM market_seller_reviews
            WHERE seller_id = :uid
            """
        ),
        {"uid": user_id},
    )).fetchone()
    count = int(row.n or 0)
    counts = [int(row.c1 or 0), int(row.c2 or 0), int(row.c3 or 0), int(row.c4 or 0), int(row.c5 or 0)]
    return (_rating_or_none(row.avg) if count else None), count, counts


@router.get("/seller/{user_id:int}", response_model=SellerProfile)
async def seller_profile(user_id: int, user: TelegramUser = Depends(get_current_user)):
    await _ensure_market_favorites()
    async with async_session() as session:
        seller_row = (await session.execute(
            text(
                """
                SELECT user_id, full_name, username, user_code, created_at
                FROM users WHERE user_id = :uid
                """
            ),
            {"uid": user_id},
        )).fetchone()

        if not seller_row:
            raise HTTPException(status_code=404, detail="Продавец не найден")

        rows = (await session.execute(
            text(LISTING_FROM + """
                WHERE m.user_id = :uid AND m.status = 'approved'
                ORDER BY m.created_at DESC
            """),
            {"uid": user_id, "viewer": user.id},
        )).fetchall()
        sold_rows = (await session.execute(
            text(LISTING_FROM + """
                WHERE m.user_id = :uid AND m.status = 'sold'
                ORDER BY m.updated_at DESC NULLS LAST, m.created_at DESC
                LIMIT 12
            """),
            {"uid": user_id, "viewer": user.id},
        )).fetchall()
        sold_count = int(await session.scalar(
            text("SELECT COUNT(*) FROM market_listings WHERE user_id = :uid AND status = 'sold'"),
            {"uid": user_id},
        ) or 0)
        review_rows = (await session.execute(
            text(
                """
                SELECT r.id, r.author_id, r.rating, r.body, r.created_at,
                       COALESCE(u.full_name, NULLIF(u.username, '')) AS author_name
                FROM market_seller_reviews r
                LEFT JOIN users u ON u.user_id = r.author_id
                WHERE r.seller_id = :uid
                ORDER BY r.created_at DESC
                LIMIT 30
                """
            ),
            {"uid": user_id},
        )).fetchall()
        rating_avg, rating_count, rating_counts = await _seller_stats(session, user_id)

    display_name = (
        seller_row.full_name
        or (f"@{seller_row.username}" if seller_row.username else f"Пользователь #{user_id}")
    )

    return SellerProfile(
        user_id=user_id,
        display_name=display_name,
        username=seller_row.username,
        city=city_from_code(seller_row.user_code),
        listings_count=len(rows),
        sold_count=sold_count,
        member_since=seller_row.created_at,
        is_self=user.id == user_id,
        rating_avg=rating_avg,
        rating_count=rating_count,
        rating_counts=rating_counts,
        reviews=[_review_item(r, user.id) for r in review_rows],
        listings=[_row_to_item(r, current_user_id=user.id) for r in rows],
        sold_listings=[_row_to_item(r, current_user_id=user.id) for r in sold_rows],
    )


@router.post("/seller/{user_id:int}/review", response_model=SellerReviewItem)
async def upsert_seller_review(
    user_id: int,
    body: SellerReviewRequest,
    user: TelegramUser = Depends(get_current_user),
):
    if user.id == user_id:
        raise HTTPException(status_code=400, detail="Нельзя оценить самого себя")
    rating, text_value = clean_review(body.rating, body.body)
    await _ensure_market_favorites()
    async with async_session() as session:
        exists = await session.scalar(
            text("SELECT 1 FROM users WHERE user_id = :uid"),
            {"uid": user_id},
        )
        if not exists:
            raise HTTPException(status_code=404, detail="Продавец не найден")
        row = (await session.execute(
            text(
                """
                INSERT INTO market_seller_reviews (seller_id, author_id, rating, body)
                VALUES (:sid, :aid, :rating, :body)
                ON CONFLICT (seller_id, author_id) DO UPDATE
                SET rating = EXCLUDED.rating,
                    body = EXCLUDED.body,
                    updated_at = NOW()
                RETURNING id, author_id, rating, body, created_at
                """
            ),
            {"sid": user_id, "aid": user.id, "rating": rating, "body": text_value},
        )).fetchone()
        await session.commit()
    return SellerReviewItem(
        id=row.id,
        author_name="",
        rating=int(row.rating),
        body=(row.body or "").strip() or None,
        created_at=row.created_at,
        is_mine=True,
    )


@router.delete("/seller/{user_id:int}/review")
async def delete_seller_review(user_id: int, user: TelegramUser = Depends(get_current_user)):
    await _ensure_market_favorites()
    async with async_session() as session:
        await session.execute(
            text(
                """
                DELETE FROM market_seller_reviews
                WHERE seller_id = :sid AND author_id = :aid
                """
            ),
            {"sid": user_id, "aid": user.id},
        )
        await session.commit()
    return {"ok": True}


# --- Витрина (только одобренные) -------------------------------------------
@router.get("", response_model=list[ListingItem])
@router.get("/", response_model=list[ListingItem])
async def list_market(
    q: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    user: TelegramUser = Depends(get_current_user),
):
    await _ensure_market_favorites()
    where = ["m.status = 'approved'"]
    params: dict = {"uid": user.id, "viewer": user.id}

    if category and category in CATEGORIES:
        where.append("m.category = :cat")
        params["cat"] = category
    place = normalize_city(city)
    if place:
        where.append("m.city = :city")
        params["city"] = place
    if q and len(q.strip()) >= 2:
        where.append("(m.title ILIKE :q OR m.description ILIKE :q)")
        params["q"] = f"%{q.strip()}%"

    where_sql = " AND ".join(where)
    async with async_session() as session:
        rows = await session.execute(
            text(LISTING_FROM + f"""
                WHERE {where_sql}
                ORDER BY m.created_at DESC
                LIMIT 100
            """),
            params,
        )
        rows = rows.fetchall()

    return [_row_to_item(r, current_user_id=user.id) for r in rows]


# --- Мои объявления ---------------------------------------------------------
@router.get("/mine", response_model=list[ListingItem])
async def my_listings(user: TelegramUser = Depends(get_current_user)):
    await _ensure_market_favorites()
    async with async_session() as session:
        rows = await session.execute(
            text(LISTING_FROM + """
                WHERE m.user_id = :uid
                ORDER BY m.created_at DESC
            """),
            {"uid": user.id, "viewer": user.id},
        )
        rows = rows.fetchall()
    return [_row_to_item(r, current_user_id=user.id) for r in rows]


# --- Модерация (только админ) ----------------------------------------------
@router.get("/moderation", response_model=list[ListingItem])
async def moderation_queue(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    await _ensure_market_favorites()
    async with async_session() as session:
        rows = await session.execute(
            text(LISTING_FROM + """
                WHERE m.status = 'pending'
                ORDER BY m.created_at ASC
            """),
            {"viewer": user.id},
        )
        rows = rows.fetchall()
    return [_row_to_item(r, current_user_id=user.id) for r in rows]


@router.get("/favorites", response_model=list[ListingItem])
async def list_favorites(user: TelegramUser = Depends(get_current_user)):
    await _ensure_market_favorites()
    async with async_session() as session:
        rows = (
            await session.execute(
                text(
                    LISTING_FROM
                    + """
                    JOIN market_favorites fav
                      ON fav.listing_id = m.id AND fav.user_id = :viewer
                    WHERE m.status = 'approved'
                    ORDER BY fav.created_at DESC
                    """
                ),
                {"viewer": user.id},
            )
        ).fetchall()
    return [_row_to_item(r, current_user_id=user.id) for r in rows]


@router.post("/{listing_id:int}/favorite")
async def toggle_favorite(listing_id: int, user: TelegramUser = Depends(get_current_user)):
    await _ensure_market_favorites()
    async with async_session() as session:
        exists = (
            await session.execute(
                text("SELECT 1 FROM market_listings WHERE id = :id AND status = 'approved'"),
                {"id": listing_id},
            )
        ).first()
        if not exists:
            raise HTTPException(status_code=404, detail="Объявление не найдено")
        already = (
            await session.execute(
                text(
                    """
                    SELECT 1 FROM market_favorites
                    WHERE user_id = :uid AND listing_id = :id
                    """
                ),
                {"uid": user.id, "id": listing_id},
            )
        ).first()
        if already:
            await session.execute(
                text(
                    "DELETE FROM market_favorites WHERE user_id = :uid AND listing_id = :id"
                ),
                {"uid": user.id, "id": listing_id},
            )
            favorited = False
        else:
            await session.execute(
                text(
                    """
                    INSERT INTO market_favorites (user_id, listing_id, created_at)
                    VALUES (:uid, :id, NOW())
                    """
                ),
                {"uid": user.id, "id": listing_id},
            )
            favorited = True
        await session.commit()
    return {"ok": True, "favorited": favorited}


@router.get("/{listing_id:int}/similar", response_model=list[ListingItem])
async def similar_listings(listing_id: int, user: TelegramUser = Depends(get_current_user)):
    await _ensure_market_favorites()
    async with async_session() as session:
        current = (
            await session.execute(
                text("SELECT category FROM market_listings WHERE id = :id"),
                {"id": listing_id},
            )
        ).first()
        if not current:
            return []
        category = current[0]
        where = "m.status = 'approved' AND m.id <> :id"
        params = {"id": listing_id, "viewer": user.id}
        if category:
            where += " AND m.category = :cat"
            params["cat"] = category
        rows = (
            await session.execute(
                text(
                    LISTING_FROM
                    + f"""
                    WHERE {where}
                    ORDER BY m.created_at DESC
                    LIMIT 8
                    """
                ),
                params,
            )
        ).fetchall()
    return [_row_to_item(r, current_user_id=user.id) for r in rows]


# --- Создать объявление -----------------------------------------------------
@router.post("")
@router.post("/")
async def create_listing(body: CreateListingRequest, user: TelegramUser = Depends(get_current_user)):
    await _ensure_market_favorites()
    photos = _clean_photos(body.photos)
    if not photos:
        raise HTTPException(status_code=400, detail="Добавьте хотя бы одно фото")

    fields = _listing_fields(body, await _seller_code(user.id))
    contact = (body.contact or "").strip() or (f"@{user.username}" if user.username else None)

    async with async_session() as session:
        row = await session.execute(
            text("""
                INSERT INTO market_listings
                    (user_id, title, description, price, currency, category, contact, photos,
                     city, condition, status, created_at, updated_at)
                VALUES
                    (:uid, :title, :descr, :price, :currency, :cat, :contact, :photos,
                     :city, :condition, 'pending', NOW(), NOW())
                RETURNING id
            """),
            {
                "uid": user.id,
                "contact": contact,
                "photos": json.dumps(photos),
                **fields,
            },
        )
        listing_id = row.scalar()
        await session.commit()

    await _notify_admins_new_listing(listing_id, body.title.strip(), contact or str(user.id))
    return {"ok": True, "id": listing_id, "status": "pending"}


# --- Детали объявления ------------------------------------------------------
@router.get("/{listing_id:int}", response_model=ListingItem)
async def get_listing(listing_id: int, user: TelegramUser = Depends(get_current_user)):
    await _ensure_market_favorites()
    async with async_session() as session:
        row = await session.execute(
            text(LISTING_FROM + " WHERE m.id = :id"),
            {"id": listing_id, "viewer": user.id},
        )
        row = row.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    # Черновик/отклон видит владелец или админ. Продано и опубликованное — все.
    if row.status not in ("approved", "sold") and row.user_id != user.id and not is_bot_admin(user):
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    return _row_to_item(row, current_user_id=user.id)


@router.patch("/{listing_id:int}")
async def update_listing(listing_id: int, body: CreateListingRequest, user: TelegramUser = Depends(get_current_user)):
    await _ensure_market_favorites()
    photos = _clean_photos(body.photos)
    if not photos:
        raise HTTPException(status_code=400, detail="Добавьте хотя бы одно фото")
    fields = _listing_fields(body, await _seller_code(user.id))
    contact = (body.contact or "").strip() or (f"@{user.username}" if user.username else None)

    async with async_session() as session:
        row = (
            await session.execute(
                text("SELECT id, user_id, status FROM market_listings WHERE id = :id"),
                {"id": listing_id},
            )
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Объявление не найдено")
        if row.user_id != user.id and not is_bot_admin(user):
            raise HTTPException(status_code=403, detail="Нет прав на изменение")

        await session.execute(
            text(
                """
                UPDATE market_listings
                SET title = :title,
                    description = :descr,
                    price = :price,
                    currency = :currency,
                    category = :cat,
                    contact = :contact,
                    photos = :photos,
                    city = :city,
                    condition = :condition,
                    status = 'pending',
                    reject_reason = NULL,
                    updated_at = NOW()
                WHERE id = :id
                """
            ),
            {
                "id": listing_id,
                "contact": contact,
                "photos": json.dumps(photos),
                **fields,
            },
        )
        await session.commit()

    await _notify_admins_new_listing(listing_id, body.title.strip(), contact or str(user.id))
    return {"ok": True, "id": listing_id, "status": "pending"}


@router.post("/{listing_id:int}/sold")
async def mark_sold(listing_id: int, user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        row = (
            await session.execute(
                text("SELECT id, user_id, status, title FROM market_listings WHERE id = :id"),
                {"id": listing_id},
            )
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Объявление не найдено")
        if row.user_id != user.id and not is_bot_admin(user):
            raise HTTPException(status_code=403, detail="Нет прав")
        if row.status != "approved":
            raise HTTPException(status_code=400, detail="Снять как проданное можно только опубликованное")
        await session.execute(
            text(
                """
                UPDATE market_listings
                SET status = 'sold', updated_at = NOW()
                WHERE id = :id
                """
            ),
            {"id": listing_id},
        )
        await session.commit()
    return {"ok": True, "status": "sold"}


# --- Удалить (владелец или админ) ------------------------------------------
@router.delete("/{listing_id:int}")
async def delete_listing(listing_id: int, user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        row = await session.execute(
            text("SELECT user_id, photos FROM market_listings WHERE id = :id"),
            {"id": listing_id},
        )
        row = row.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Объявление не найдено")
        if row.user_id != user.id and not is_bot_admin(user):
            raise HTTPException(status_code=403, detail="Нет прав на удаление")

        await session.execute(text("DELETE FROM market_listings WHERE id = :id"), {"id": listing_id})
        await session.commit()

    # Чистим файлы фото (best-effort).
    try:
        for name in json.loads(row.photos or "[]"):
            p = os.path.join(MEDIA_DIR, os.path.basename(name))
            if os.path.exists(p):
                os.remove(p)
    except Exception:
        pass

    return {"ok": True}


# --- Одобрить (админ) -------------------------------------------------------
@router.post("/{listing_id:int}/approve")
async def approve_listing(listing_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    async with async_session() as session:
        res = await session.execute(
            text("""
                UPDATE market_listings
                SET status = 'approved', reject_reason = NULL, updated_at = NOW()
                WHERE id = :id
                RETURNING user_id, title
            """),
            {"id": listing_id},
        )
        row = res.fetchone()
        await session.commit()
    if not row:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    from services.inbox import deliver_note

    await deliver_note(
        int(row.user_id),
        "market_ok",
        {"listing_id": int(listing_id), "title": str(row.title or "")},
    )
    return {"ok": True}


# --- Отклонить (админ) ------------------------------------------------------
@router.post("/{listing_id:int}/reject")
async def reject_listing(listing_id: int, body: RejectRequest, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    reason = (body.reason or "").strip() or None
    async with async_session() as session:
        res = await session.execute(
            text("""
                UPDATE market_listings
                SET status = 'rejected', reject_reason = :reason, updated_at = NOW()
                WHERE id = :id
                RETURNING user_id, title
            """),
            {"id": listing_id, "reason": reason},
        )
        row = res.fetchone()
        await session.commit()
    if not row:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    from services.inbox import deliver_note

    await deliver_note(
        int(row.user_id),
        "market_no",
        {
            "listing_id": int(listing_id),
            "title": str(row.title or ""),
            "reason": reason or "",
        },
    )
    return {"ok": True}


# --- Написать продавцу (карточка + сообщение) --------------------------------
@router.post("/{listing_id:int}/contact")
async def contact_seller(
    listing_id: int,
    body: ContactSellerRequest,
    user: TelegramUser = Depends(get_current_user),
):
    async with async_session() as session:
        row = await session.execute(
            text(LISTING_FROM + " WHERE m.id = :id"),
            {"id": listing_id, "viewer": user.id},
        )
        row = row.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    if row.status != "approved":
        raise HTTPException(status_code=400, detail="Объявление недоступно")
    if row.user_id == user.id:
        raise HTTPException(status_code=400, detail="Нельзя написать самому себе")

    buyer_name = " ".join(
        p for p in [user.first_name or "", user.last_name or ""] if p
    ).strip() or (f"@{user.username}" if user.username else f"ID {user.id}")

    price_txt = _format_price(row.price, row.currency or "TJS")
    cat_label = CATEGORIES.get(row.category, row.category or "")
    user_msg = (body.message or "").strip() or "Здравствуйте! Интересует это объявление."

    caption = (
        "🛒 <b>Запрос по объявлению</b>\n\n"
        f"📦 <b>{row.title}</b>\n"
        f"💰 {price_txt}\n"
    )
    if cat_label:
        caption += f"🏷 {cat_label}\n"
    if row.description:
        desc = (row.description or "").strip()
        if len(desc) > 200:
            desc = desc[:200] + "…"
        caption += f"📝 {desc}\n"
    caption += (
        f"\n👤 <b>Покупатель:</b> {buyer_name}\n"
        f"💬 <b>Сообщение:</b>\n{user_msg}"
    )

    reply_markup = {
        "inline_keyboard": [
            [{"text": "💬 Ответить покупателю", "url": f"tg://user?id={user.id}"}]
        ]
    }

    photos = []
    try:
        photos = json.loads(row.photos or "[]")
    except (TypeError, ValueError):
        photos = []

    sent = await _notify_user_card(
        row.user_id,
        caption,
        photos[0] if photos else None,
        reply_markup=reply_markup,
    )
    if not sent:
        raise HTTPException(status_code=502, detail="Не удалось отправить сообщение продавцу")

    await _notify_user(
        user.id,
        "✅ Сообщение отправлено продавцу.\n\n"
        f"📦 {row.title}\n"
        "Ожидайте ответа в Telegram.",
    )
    return {"ok": True}


def _format_price(price, currency: str) -> str:
    if price is None:
        return "Цена договорная"
    labels = {"TJS": "смн", "USD": "$", "RUB": "₽"}
    unit = labels.get(currency, currency or "")
    try:
        n = float(price)
        txt = f"{n:,.0f}".replace(",", " ") if n == int(n) else f"{n:,.2f}".replace(",", " ")
    except (TypeError, ValueError):
        txt = str(price)
    return f"{txt} {unit}".strip()


async def _notify_user_card(
    user_id: int,
    caption: str,
    photo_name: Optional[str],
    *,
    reply_markup: Optional[dict] = None,
) -> bool:
    if not BOT_TOKEN or not user_id:
        return False
    try:
        import httpx

        async with httpx.AsyncClient(timeout=20) as client:
            base = f"{TELEGRAM_API_BASE}/bot{BOT_TOKEN}"
            payload = {
                "chat_id": user_id,
                "parse_mode": "HTML",
                "caption": caption[:1024],
            }
            if reply_markup:
                payload["reply_markup"] = json.dumps(reply_markup)

            if photo_name:
                path = os.path.join(MEDIA_DIR, os.path.basename(photo_name))
                if os.path.exists(path):
                    with open(path, "rb") as f:
                        files = {"photo": f}
                        r = await client.post(f"{base}/sendPhoto", data=payload, files=files)
                    return r.status_code == 200

            r = await client.post(
                f"{base}/sendMessage",
                json={
                    "chat_id": user_id,
                    "parse_mode": "HTML",
                    "text": caption[:4096],
                    **({"reply_markup": reply_markup} if reply_markup else {}),
                },
            )
            return r.status_code == 200
    except Exception:
        return False


# --- Синхронизация из logistics_bot (внутренний) -----------------------------
@router.post("/internal/sync")
async def internal_sync_listing(
    x_sync_key: Annotated[str, Header(alias="X-Sync-Key")],
    seller_id: Annotated[int, Form()],
    seller_name: Annotated[str, Form()],
    seller_phone: Annotated[str, Form()] = "",
    title: Annotated[str, Form()] = "",
    city: Annotated[str, Form()] = "",
    category: Annotated[str, Form()] = "other",
    price: Annotated[float, Form()] = 0,
    photo: UploadFile = File(...),
):
    if not SYNC_KEY or x_sync_key != SYNC_KEY:
        raise HTTPException(status_code=403, detail="Forbidden")

    title = title.strip()
    city = city.strip()
    category = category.strip() if category else "other"
    if category not in CATEGORIES:
        category = "other"
    if len(title) < 2:
        raise HTTPException(status_code=400, detail="Title too short")
    if price <= 0:
        raise HTTPException(status_code=400, detail="Price must be positive")

    ext = os.path.splitext(photo.filename or "")[1].lower()
    if ext not in ALLOWED_EXT:
        ext = ".jpg"
    data = await photo.read()
    if not data or len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="Bad photo")

    name = f"{uuid.uuid4().hex}{ext}"
    with open(os.path.join(MEDIA_DIR, name), "wb") as f:
        f.write(data)

    contact = (seller_phone or "").strip() or str(seller_id)
    seller_label = (seller_name or "").strip() or str(seller_id)

    from services.banned_users import BAN_MESSAGE, is_phone_banned, is_user_banned
    if await is_user_banned(seller_id) or await is_phone_banned(contact):
        raise HTTPException(status_code=403, detail=BAN_MESSAGE)

    await _ensure_market_favorites()
    place = city_from_code(await _seller_code(seller_id)) or normalize_city(city)

    async with async_session() as session:
        await session.execute(
            text("""
                INSERT INTO users (user_id, full_name, phone)
                VALUES (:uid, :name, :phone)
                ON CONFLICT (user_id) DO UPDATE
                SET full_name = EXCLUDED.full_name,
                    phone = COALESCE(NULLIF(EXCLUDED.phone, ''), users.phone)
            """),
            {"uid": seller_id, "name": seller_label[:120], "phone": contact[:40]},
        )
        row = await session.execute(
            text("""
                INSERT INTO market_listings
                    (user_id, title, description, price, currency, category, contact, photos,
                     city, status, created_at, updated_at)
                VALUES
                    (:uid, :title, NULL, :price, 'TJS', :cat, :contact, :photos,
                     :city, 'pending', NOW(), NOW())
                RETURNING id
            """),
            {
                "uid": seller_id,
                "title": title[:140],
                "price": price,
                "cat": category,
                "contact": contact[:160],
                "photos": json.dumps([name]),
                "city": place,
            },
        )
        listing_id = row.scalar()
        await session.commit()

    await _notify_admins_new_listing(listing_id, title, seller_label)
    return {"ok": True, "id": listing_id}


async def _notify_user(user_id: int, text_msg: str) -> None:
    if not BOT_TOKEN or not user_id:
        return
    try:
        import httpx
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(
                f"{TELEGRAM_API_BASE}/bot{BOT_TOKEN}/sendMessage",
                json={"chat_id": user_id, "text": text_msg},
            )
    except Exception:
        pass
