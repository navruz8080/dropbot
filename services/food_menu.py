"""Заведения и меню для сервиса «Еда»."""
from __future__ import annotations

import os
import uuid
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import text as sql_text

from database.db import async_session

_MONEY = Decimal("0.01")
_MAX_PRICE = Decimal("100000")
_ALLOWED = {".jpg", ".jpeg", ".png", ".webp"}
MEDIA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "webapp",
    "media",
    "food",
)

_VENUES = """
CREATE TABLE IF NOT EXISTS food_venues (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    sign_photo VARCHAR(80),
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
)
"""

_DISHES = """
CREATE TABLE IF NOT EXISTS food_dishes (
    id SERIAL PRIMARY KEY,
    venue_id INTEGER NOT NULL REFERENCES food_venues(id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL,
    price NUMERIC(12,2) NOT NULL,
    photo VARCHAR(80),
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
)
"""


class FoodInputError(ValueError):
    pass


def clean_name(value, label: str = "Название") -> str:
    name = " ".join(str(value or "").split())
    if not name:
        raise FoodInputError(f"{label} обязательно")
    if len(name) > 120:
        raise FoodInputError(f"{label} слишком длинное")
    return name


def parse_price(value) -> Decimal:
    try:
        raw = Decimal(str(value or "").replace(",", ".").replace(" ", "").strip() or "0")
    except InvalidOperation as exc:
        raise FoodInputError("Цена должна быть числом") from exc
    if raw <= 0 or raw > _MAX_PRICE:
        raise FoodInputError("Укажите цену в сомони")
    return raw.quantize(_MONEY, rounding=ROUND_HALF_UP)


def photo_ext(filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext == ".jpeg":
        ext = ".jpg"
    if ext not in _ALLOWED:
        raise FoodInputError("Можно загрузить jpg, png или webp")
    return ".jpg" if ext == ".jpeg" else ext


async def ensure_food_menu() -> None:
    async with async_session() as session:
        await session.execute(sql_text(_VENUES))
        await session.execute(sql_text(_DISHES))
        await session.commit()
    os.makedirs(MEDIA_DIR, exist_ok=True)


def save_photo(data: bytes, filename: str) -> str:
    if not data:
        raise FoodInputError("Пустой файл")
    if len(data) > 8 * 1024 * 1024:
        raise FoodInputError("Файл слишком большой (макс. 8 МБ)")
    ext = photo_ext(filename)
    name = f"{uuid.uuid4().hex}{ext}"
    os.makedirs(MEDIA_DIR, exist_ok=True)
    with open(os.path.join(MEDIA_DIR, name), "wb") as handle:
        handle.write(data)
    return name


def media_path(name: str) -> str:
    base = os.path.basename(name or "")
    if not base or base != name:
        raise FoodInputError("Некорректное имя файла")
    return os.path.join(MEDIA_DIR, base)


def _venue(row, dishes=None) -> dict:
    payload = {
        "id": int(row[0]),
        "name": row[1],
        "sign_photo": row[2],
    }
    if dishes is not None:
        payload["dishes"] = dishes
    return payload


def _dish(row) -> dict:
    return {
        "id": int(row[0]),
        "venue_id": int(row[1]),
        "name": row[2],
        "price": float(row[3]),
        "photo": row[4],
    }


async def list_venues() -> list[dict]:
    await ensure_food_menu()
    async with async_session() as session:
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, name, sign_photo
                    FROM food_venues
                    ORDER BY id DESC
                    """
                )
            )
        ).fetchall()
    return [_venue(row) for row in rows]


async def get_venue(venue_id: int) -> dict | None:
    await ensure_food_menu()
    async with async_session() as session:
        row = (
            await session.execute(
                sql_text("SELECT id, name, sign_photo FROM food_venues WHERE id = :id"),
                {"id": int(venue_id)},
            )
        ).first()
        if not row:
            return None
        dishes = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, venue_id, name, price, photo
                    FROM food_dishes
                    WHERE venue_id = :id
                    ORDER BY sort_order, id
                    """
                ),
                {"id": int(venue_id)},
            )
        ).fetchall()
    return _venue(row, [_dish(item) for item in dishes])


async def create_venue(name: str, photo_name: str | None) -> dict:
    title = clean_name(name, "Название заведения")
    await ensure_food_menu()
    async with async_session() as session:
        venue_id = int(
            (
                await session.execute(
                    sql_text(
                        """
                        INSERT INTO food_venues (name, sign_photo)
                        VALUES (:name, :photo)
                        RETURNING id
                        """
                    ),
                    {"name": title, "photo": photo_name},
                )
            ).scalar()
        )
        await session.commit()
    found = await get_venue(venue_id)
    if not found:
        raise LookupError("Заведение не найдено")
    return found


async def add_dish(venue_id: int, name: str, price, photo_name: str | None) -> dict:
    title = clean_name(name, "Название блюда")
    amount = parse_price(price)
    await ensure_food_menu()
    async with async_session() as session:
        exists = (
            await session.execute(
                sql_text("SELECT id FROM food_venues WHERE id = :id"),
                {"id": int(venue_id)},
            )
        ).first()
        if not exists:
            raise LookupError("Заведение не найдено")
        await session.execute(
            sql_text(
                """
                INSERT INTO food_dishes (venue_id, name, price, photo)
                VALUES (:venue_id, :name, :price, :photo)
                """
            ),
            {
                "venue_id": int(venue_id),
                "name": title,
                "price": amount,
                "photo": photo_name,
            },
        )
        await session.commit()
    found = await get_venue(int(venue_id))
    if not found:
        raise LookupError("Заведение не найдено")
    return found


async def delete_venue(venue_id: int) -> None:
    await ensure_food_menu()
    async with async_session() as session:
        result = await session.execute(
            sql_text("DELETE FROM food_venues WHERE id = :id"),
            {"id": int(venue_id)},
        )
        await session.commit()
        if not result.rowcount:
            raise LookupError("Заведение не найдено")


async def delete_dish(dish_id: int) -> None:
    await ensure_food_menu()
    async with async_session() as session:
        result = await session.execute(
            sql_text("DELETE FROM food_dishes WHERE id = :id"),
            {"id": int(dish_id)},
        )
        await session.commit()
        if not result.rowcount:
            raise LookupError("Блюдо не найдено")
