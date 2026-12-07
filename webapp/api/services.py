"""
API: дополнительные услуги (склад Иу) — та же логика, что в боте (services/additional_services.py).
"""
from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from datetime import datetime
from sqlalchemy import text

import sys, os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.db import async_session
from webapp.auth import TelegramUser, get_current_user
from services.additional_services import (
    SERVICE_ITEMS,
    calculate_service_price,
    create_service_request,
    ensure_service_requests_table,
    get_service_item,
    get_user_loyalty_level,
    get_user_loyalty_card,
    status_label,
)
from services.users import get_user_language

router = APIRouter(prefix="/services", tags=["services"])

_EMOJI_LEAD = re.compile(
    r"^[\s\ufe0f]*(?:[\U0001F300-\U0001FAFF\U00002700-\U000027BF\U0001F600-\U0001F64F\U0001F680-\U0001F6FF\U0001F900-\U0001F9FF]+[\s\ufe0f]*)+"
)


def _strip_leading_emoji(title: str) -> str:
    if not title:
        return ""
    t = _EMOJI_LEAD.sub("", title).strip()
    return t or title.strip()


class ServiceCatalogItem(BaseModel):
    id: int
    service_key: str
    name: str
    description: str
    pricing_note: str
    base_price: float
    requires_declared_value: bool


class EligibleTrack(BaseModel):
    """Посылки, для которых логично заказать услугу на складе Иу."""
    id: int
    track_number: str
    status: str
    status_label: str


# Короткие подписи для выпадающего списка в мини-аппе
_ELIGIBLE_STATUS_LABEL_RU = {
    "AWAITING_IU": "Ждём в Китае",
    "IU_STOCK": "Принят в Китае",
    "IN_TRANSIT": "Едет из Китая",
    "PENDING": "Ожидает отправки",
}


class LoyaltyContext(BaseModel):
    loyalty_level: str
    loyalty_discount_percent: float
    issued_count: int
    next_level: Optional[str] = None
    remaining_to_next: int = 0


class PricePreview(BaseModel):
    base_price: float
    discount_percent: float
    final_price: float
    loyalty_level: str


class ServiceRequestItem(BaseModel):
    id: int
    service_name: str
    track_number: str
    status: str
    status_label: str
    comment: Optional[str] = None
    declared_value: Optional[float] = None
    base_price: float = 0
    discount_percent: float = 0
    final_price: float = 0
    created_at: Optional[datetime] = None


class CreateServiceRequest(BaseModel):
    service_key: str = Field(..., min_length=1, max_length=64)
    track_number: str = Field(..., min_length=3, max_length=120)
    comment: Optional[str] = None
    declared_value: Optional[float] = None


class PreviewRequest(BaseModel):
    service_key: str = Field(..., min_length=1, max_length=64)
    declared_value: Optional[float] = None


def _lang_field(lang: str, base: str) -> str:
    if lang in ("ru", "tj", "uz"):
        return f"{base}_{lang}"
    return f"{base}_ru"


def _localized_catalog_row(row, lang: str) -> tuple[str, str, str]:
    """name, description, pricing_note"""
    m = row._mapping
    name = m.get(_lang_field(lang, "name")) or m["name_ru"]
    desc = m.get(_lang_field(lang, "description")) or m["description_ru"]
    note = m.get(_lang_field(lang, "pricing_note")) or m["pricing_note_ru"]
    return str(name), str(desc), str(note)


def _fallback_catalog(lang: str) -> list[ServiceCatalogItem]:
    """Если в БД ещё нет строк — тот же список, что в боте (SERVICE_ITEMS)."""
    safe = lang if lang in ("ru", "tj", "uz") else "ru"
    out: list[ServiceCatalogItem] = []
    for idx, item in enumerate(SERVICE_ITEMS, start=1):
        name = item.title.get(safe, item.title["ru"])
        desc = item.description.get(safe, item.description["ru"])
        note = item.pricing_note.get(safe, item.pricing_note["ru"])
        out.append(
            ServiceCatalogItem(
                id=idx,
                service_key=item.key,
                name=_strip_leading_emoji(name),
                description=desc,
                pricing_note=note,
                base_price=float(item.base_price),
                requires_declared_value=(item.key == "insurance"),
            )
        )
    return out


def _rows_to_catalog(rows, lang: str) -> list[ServiceCatalogItem]:
    out: list[ServiceCatalogItem] = []
    for r in rows:
        name, desc, note = _localized_catalog_row(r, lang)
        sk = str(r._mapping["service_key"])
        out.append(
            ServiceCatalogItem(
                id=int(r._mapping["id"]),
                service_key=sk,
                name=_strip_leading_emoji(name),
                description=desc,
                pricing_note=note,
                base_price=float(r._mapping["base_price"] or 0),
                requires_declared_value=(sk == "insurance"),
            )
        )
    return out


@router.get("/context", response_model=LoyaltyContext)
async def get_services_context(user: TelegramUser = Depends(get_current_user)):
    card = await get_user_loyalty_card(user.id)
    return LoyaltyContext(
        loyalty_level=card["level"],
        loyalty_discount_percent=float(card["current_discount"]),
        issued_count=int(card["issued_count"]),
        next_level=card.get("next_level"),
        remaining_to_next=int(card.get("remaining_to_next") or 0),
    )


@router.get("/catalog", response_model=list[ServiceCatalogItem])
async def get_catalog(user: TelegramUser = Depends(get_current_user)):
    """
    Создаёт/заполняет таблицу каталога при первом обращении (как при первой заявке в боте),
    иначе мини-апп видел пустой список.
    """
    lang = await get_user_language(user.id)
    try:
        async with async_session() as session:
            await ensure_service_requests_table(session)
            result = await session.execute(
                text(
                    """
                    SELECT id, service_key,
                           name_ru, name_tj, name_uz,
                           description_ru, description_tj, description_uz,
                           pricing_note_ru, pricing_note_tj, pricing_note_uz,
                           base_price
                    FROM additional_services
                    WHERE COALESCE(is_active, TRUE)
                    ORDER BY id
                    """
                )
            )
            rows = result.fetchall()
            await session.commit()
        if not rows:
            return _fallback_catalog(lang)
        return _rows_to_catalog(rows, lang)
    except Exception:
        return _fallback_catalog(lang)


@router.get("/eligible-tracks", response_model=list[EligibleTrack])
@router.get("/eligible_tracks", response_model=list[EligibleTrack])
async def get_eligible_tracks(user: TelegramUser = Depends(get_current_user)):
    """
    AWAITING_IU, IN_TRANSIT — в списке (IN_TRANSIT — посылки, добавленные через мини-апп до исправления статуса).
    Старый текст статуса из модели — «Ожидается на складе ИУ».
    IU_STOCK — только «принят в Иу» за сегодня (календарный день Asia/Dushanbe).
    """
    async with async_session() as session:
        result = await session.execute(
            text(
                """
                SELECT p.id, p.track_number, p.status
                FROM packages p
                WHERE p.user_id = :uid
                  AND (
                    /* Коды (как в боте); TRIM/UPPER — пробелы и регистр из старых записей */
                    TRIM(UPPER(COALESCE(p.status, ''))) IN ('AWAITING_IU', 'IN_TRANSIT', 'PENDING')
                    /* IN_TRANSIT — раньше мини-апп при добавлении посылки писал IN_TRANSIT вместо AWAITING_IU */
                    OR TRIM(COALESCE(p.status, '')) IN ('Ожидается на складе ИУ', 'Ожидается на складе Иу')
                    OR (
                      TRIM(UPPER(COALESCE(p.status, ''))) = 'IU_STOCK'
                      AND to_char(
                            timezone('Asia/Dushanbe', p.updated_at::timestamptz),
                            'YYYY-MM-DD'
                          )
                          = to_char(timezone('Asia/Dushanbe', now()), 'YYYY-MM-DD')
                    )
                  )
                ORDER BY p.updated_at DESC
                """
            ),
            {"uid": user.id},
        )
        rows = result.fetchall()

    out: list[EligibleTrack] = []
    for r in rows:
        m = r._mapping
        st = str(m["status"] or "")
        out.append(
            EligibleTrack(
                id=int(m["id"]),
                track_number=str(m["track_number"]).strip(),
                status=st,
                status_label=_ELIGIBLE_STATUS_LABEL_RU.get(st, st),
            )
        )
    return out


@router.post("/preview", response_model=PricePreview)
async def preview_price(body: PreviewRequest, user: TelegramUser = Depends(get_current_user)):
    item = get_service_item(body.service_key)
    if not item:
        raise HTTPException(status_code=404, detail="Услуга не найдена")
    if body.service_key == "insurance":
        if body.declared_value is None or body.declared_value <= 0:
            raise HTTPException(status_code=400, detail="Укажите заявленную стоимость для страховки")
    loyalty = await get_user_loyalty_level(user.id)
    base, disc, final = calculate_service_price(
        body.service_key,
        loyalty,
        declared_value=body.declared_value,
    )
    return PricePreview(
        base_price=base,
        discount_percent=disc,
        final_price=final,
        loyalty_level=loyalty,
    )


def _fetch_requests_sync(rows, lang: str) -> list[ServiceRequestItem]:
    items: list[ServiceRequestItem] = []
    for r in rows:
        m = r._mapping
        name = m.get(_lang_field(lang, "name")) or m["name_ru"]
        st = str(m.get("status") or "new")
        items.append(
            ServiceRequestItem(
                id=int(m["id"]),
                service_name=_strip_leading_emoji(str(name)),
                track_number=str(m["track_number"]),
                status=st,
                status_label=status_label(st, lang),
                comment=m.get("comment"),
                declared_value=float(m["declared_value"]) if m.get("declared_value") is not None else None,
                base_price=float(m["base_price"] or 0),
                discount_percent=float(m["discount_percent"] or 0),
                final_price=float(m["final_price"] or 0),
                created_at=m.get("created_at"),
            )
        )
    return items


async def _my_requests_impl(user_id: int, lang: str):
    async with async_session() as session:
        await ensure_service_requests_table(session)
        await session.commit()
        result = await session.execute(
            text(
                """
                SELECT sr.id, sr.track_number, sr.status, sr.comment, sr.declared_value,
                       sr.created_at, sr.base_price, sr.discount_percent, sr.final_price,
                       ads.name_ru, ads.name_tj, ads.name_uz
                FROM service_requests sr
                JOIN additional_services ads ON ads.service_key = sr.service_key
                WHERE sr.user_id = :uid
                ORDER BY sr.created_at DESC
                """
            ),
            {"uid": user_id},
        )
        rows = result.fetchall()
    return _fetch_requests_sync(rows, lang)


@router.get("/my-requests", response_model=list[ServiceRequestItem])
async def get_my_requests(user: TelegramUser = Depends(get_current_user)):
    lang = await get_user_language(user.id)
    return await _my_requests_impl(user.id, lang)


@router.get("/requests", response_model=list[ServiceRequestItem])
async def get_my_requests_alias(user: TelegramUser = Depends(get_current_user)):
    """Совместимость со старым клиентом мини-приложения."""
    lang = await get_user_language(user.id)
    return await _my_requests_impl(user.id, lang)


@router.post("/request")
async def create_request(body: CreateServiceRequest, user: TelegramUser = Depends(get_current_user)):
    lang = await get_user_language(user.id)
    item = get_service_item(body.service_key)
    if not item:
        raise HTTPException(status_code=404, detail="Услуга не найдена")

    track = (body.track_number or "").strip()
    if len(track) < 3:
        raise HTTPException(status_code=400, detail="Введите корректный трек-номер")

    if body.service_key == "insurance":
        if body.declared_value is None or body.declared_value <= 0:
            raise HTTPException(status_code=400, detail="Для страховки укажите заявленную стоимость (сомони)")

    comment = (body.comment or "").strip()
    comment = None if not comment or comment == "-" else comment[:500]

    async with async_session() as session:
        pkg = await session.execute(
            text(
                """
                SELECT id FROM packages
                WHERE user_id = :uid AND UPPER(TRIM(track_number)) = UPPER(TRIM(:track))
                LIMIT 1
                """
            ),
            {"uid": user.id, "track": track},
        )
        if not pkg.fetchone():
            raise HTTPException(
                status_code=404,
                detail="Посылка с таким треком не найдена. Услуга доступна только для ваших треков.",
            )

    loyalty_level = await get_user_loyalty_level(user.id)
    base_price, discount_percent, final_price = calculate_service_price(
        body.service_key,
        loyalty_level,
        declared_value=float(body.declared_value) if body.declared_value is not None else None,
    )

    request_id = await create_service_request(
        user_id=user.id,
        track_number=track,
        service_key=body.service_key,
        loyalty_level=loyalty_level,
        base_price=base_price,
        discount_percent=discount_percent,
        final_price=final_price,
        declared_value=float(body.declared_value) if body.declared_value is not None else None,
        comment=comment,
    )

    return {
        "ok": True,
        "request_id": request_id,
        "final_price": final_price,
        "base_price": base_price,
        "discount_percent": discount_percent,
        "status_label": status_label("new", lang),
    }
