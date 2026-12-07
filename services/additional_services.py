from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from database.db import async_session


@dataclass(frozen=True)
class ServiceItem:
    key: str
    title: dict[str, str]
    description: dict[str, str]
    pricing_note: dict[str, str]
    base_price: float
    insurance_percent: Optional[float] = None
    insurance_min_price: Optional[float] = None


SERVICE_ITEMS: tuple[ServiceItem, ...] = (
    ServiceItem(
        key="insurance",
        title={"ru": "🛡 Страховка", "tj": "🛡 Суғурта", "uz": "🛡 Суғурта"},
        description={
            "ru": "Страхование товара по заявленной стоимости.",
            "tj": "Суғуртакунии мол аз рӯи арзиши эълоншуда.",
            "uz": "Товарни эълон қилинган қиймат бўйича суғурта қилиш.",
        },
        pricing_note={
            "ru": "2% от стоимости, минимум 30 сомони.",
            "tj": "2% аз арзиш, ҳадди ақал 30 сомонӣ.",
            "uz": "Қийматдан 2%, камида 30 сомони.",
        },
        base_price=30.0,
        insurance_percent=2.0,
        insurance_min_price=30.0,
    ),
    ServiceItem(
        key="repack",
        title={"ru": "📦 Переупаковка", "tj": "📦 Бастабандии дубора", "uz": "📦 Қайта қадоқлаш"},
        description={
            "ru": "Усиление упаковки для безопасной доставки.",
            "tj": "Мустаҳкам кардани бастабандӣ барои интиқоли бехатар.",
            "uz": "Хавфсиз етказиш учун қадоқни мустаҳкамлаш.",
        },
        pricing_note={
            "ru": "От 25 сомони, зависит от объема работ.",
            "tj": "Аз 25 сомонӣ, аз ҳаҷми кор вобаста аст.",
            "uz": "25 сомонидан бошлаб, иш ҳажмига боғлиқ.",
        },
        base_price=25.0,
    ),
    ServiceItem(
        key="inspection_match",
        title={"ru": "🔍 Проверка соответствия", "tj": "🔍 Санҷиши мувофиқат", "uz": "🔍 Мосликни текшириш"},
        description={
            "ru": "Проверим модель, цвет и комплектность.",
            "tj": "Модел, ранг ва комплектро месанҷем.",
            "uz": "Модель, ранг ва комплектацияни текширамиз.",
        },
        pricing_note={
            "ru": "35 сомони за 1 товар (+15 за каждый следующий).",
            "tj": "35 сомонӣ барои 1 мол (+15 барои ҳар яки дигар).",
            "uz": "1 товар учун 35 сомони (+кейингисига +15).",
        },
        base_price=35.0,
    ),
    ServiceItem(
        key="inspection_work",
        title={
            "ru": "⚙️ Проверка работоспособности",
            "tj": "⚙️ Санҷиши коршоямӣ",
            "uz": "⚙️ Ишлашини текшириш",
        },
        description={
            "ru": "Базовый запуск и фото/видео-отчет по проверке.",
            "tj": "Санҷиши ибтидоӣ ва ҳисоботи фото/видео.",
            "uz": "Базавий текширув ва фото/видео ҳисобот.",
        },
        pricing_note={
            "ru": "От 50 сомони, зависит от типа техники.",
            "tj": "Аз 50 сомонӣ, аз намуди техника вобаста аст.",
            "uz": "50 сомонидан бошлаб, техника турига боғлиқ.",
        },
        base_price=50.0,
    ),
)


LOYALTY_LEVELS = (
    ("gold", 20),
    ("silver", 8),
    ("bronze", 3),
)

LOYALTY_DISCOUNTS = {
    "starter": 0.0,
    "bronze": 5.0,
    "silver": 10.0,
    "gold": 15.0,
}


STATUS_LABELS = {
    "new": {"ru": "Новая", "tj": "Нав", "uz": "Янги"},
    "in_progress": {"ru": "В работе", "tj": "Дар кор", "uz": "Ишда"},
    "done": {"ru": "Готово", "tj": "Тайёр", "uz": "Тайёр"},
    "cancelled": {"ru": "Отменена", "tj": "Бекор", "uz": "Бекор"},
}


def get_service_item(service_key: str) -> Optional[ServiceItem]:
    for item in SERVICE_ITEMS:
        if item.key == service_key:
            return item
    return None


def get_service_catalog(lang: str) -> list[dict]:
    safe_lang = lang if lang in {"ru", "tj", "uz"} else "ru"
    return [
        {
            "key": item.key,
            "title": item.title.get(safe_lang, item.title["ru"]),
            "description": item.description.get(safe_lang, item.description["ru"]),
            "pricing_note": item.pricing_note.get(safe_lang, item.pricing_note["ru"]),
        }
        for item in SERVICE_ITEMS
    ]


def loyalty_level_label(level: str, lang: str) -> str:
    labels = {
        "ru": {"starter": "Starter", "bronze": "Bronze", "silver": "Silver", "gold": "Gold"},
        "tj": {"starter": "Starter", "bronze": "Bronze", "silver": "Silver", "gold": "Gold"},
        "uz": {"starter": "Starter", "bronze": "Bronze", "silver": "Silver", "gold": "Gold"},
    }
    safe_lang = lang if lang in labels else "ru"
    return labels[safe_lang].get(level, "Starter")


def status_label(status: str, lang: str) -> str:
    safe_lang = lang if lang in {"ru", "tj", "uz"} else "ru"
    return STATUS_LABELS.get(status, STATUS_LABELS["new"]).get(safe_lang, status)


async def ensure_service_requests_table(session: AsyncSession) -> None:
    await session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS additional_services (
                id SERIAL PRIMARY KEY,
                service_key VARCHAR(64) UNIQUE NOT NULL,
                name_ru VARCHAR(200) NOT NULL,
                name_tj VARCHAR(200) NOT NULL,
                name_uz VARCHAR(200) NOT NULL,
                description_ru TEXT NOT NULL,
                description_tj TEXT NOT NULL,
                description_uz TEXT NOT NULL,
                pricing_note_ru TEXT NOT NULL,
                pricing_note_tj TEXT NOT NULL,
                pricing_note_uz TEXT NOT NULL,
                base_price NUMERIC(12,2) NOT NULL DEFAULT 0,
                insurance_percent NUMERIC(5,2),
                insurance_min_price NUMERIC(12,2),
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
            """
        )
    )

    await session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS service_requests (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                package_id INTEGER,
                track_number VARCHAR(120) NOT NULL,
                service_key VARCHAR(64) NOT NULL,
                declared_value NUMERIC(12,2),
                base_price NUMERIC(12,2) NOT NULL,
                discount_percent NUMERIC(5,2) NOT NULL DEFAULT 0,
                final_price NUMERIC(12,2) NOT NULL,
                loyalty_level VARCHAR(20) NOT NULL DEFAULT 'starter',
                comment TEXT,
                photo_report_required BOOLEAN NOT NULL DEFAULT TRUE,
                status VARCHAR(20) NOT NULL DEFAULT 'new',
                assigned_worker_id BIGINT,
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
            """
        )
    )
    await session.execute(text("CREATE INDEX IF NOT EXISTS idx_service_requests_user_id ON service_requests(user_id)"))
    await session.execute(text("CREATE INDEX IF NOT EXISTS idx_service_requests_status ON service_requests(status)"))
    await session.execute(text("CREATE INDEX IF NOT EXISTS idx_service_requests_created_at ON service_requests(created_at DESC)"))

    await session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS service_request_reports (
                id SERIAL PRIMARY KEY,
                request_id INTEGER NOT NULL REFERENCES service_requests(id) ON DELETE CASCADE,
                media_type VARCHAR(20) NOT NULL,
                file_id VARCHAR(255) NOT NULL,
                caption TEXT,
                created_by BIGINT,
                created_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
            """
        )
    )
    await session.execute(text("CREATE INDEX IF NOT EXISTS idx_service_reports_request_id ON service_request_reports(request_id)"))

    await session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS service_request_status_log (
                id SERIAL PRIMARY KEY,
                request_id INTEGER NOT NULL REFERENCES service_requests(id) ON DELETE CASCADE,
                old_status VARCHAR(20),
                new_status VARCHAR(20) NOT NULL,
                changed_by BIGINT,
                note TEXT,
                created_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
            """
        )
    )
    await session.execute(text("CREATE INDEX IF NOT EXISTS idx_service_status_log_request_id ON service_request_status_log(request_id)"))

    # Заполняем каталог услуг, если пусто.
    for item in SERVICE_ITEMS:
        await session.execute(
            text(
                """
                INSERT INTO additional_services (
                    service_key,
                    name_ru, name_tj, name_uz,
                    description_ru, description_tj, description_uz,
                    pricing_note_ru, pricing_note_tj, pricing_note_uz,
                    base_price, insurance_percent, insurance_min_price
                )
                VALUES (
                    :service_key,
                    :name_ru, :name_tj, :name_uz,
                    :description_ru, :description_tj, :description_uz,
                    :pricing_note_ru, :pricing_note_tj, :pricing_note_uz,
                    :base_price, :insurance_percent, :insurance_min_price
                )
                ON CONFLICT (service_key) DO NOTHING
                """
            ),
            {
                "service_key": item.key,
                "name_ru": item.title["ru"],
                "name_tj": item.title["tj"],
                "name_uz": item.title["uz"],
                "description_ru": item.description["ru"],
                "description_tj": item.description["tj"],
                "description_uz": item.description["uz"],
                "pricing_note_ru": item.pricing_note["ru"],
                "pricing_note_tj": item.pricing_note["tj"],
                "pricing_note_uz": item.pricing_note["uz"],
                "base_price": item.base_price,
                "insurance_percent": item.insurance_percent,
                "insurance_min_price": item.insurance_min_price,
            },
        )


async def get_user_loyalty_level(user_id: int) -> str:
    async with async_session() as session:
        result = await session.execute(
            text(
                """
                SELECT COUNT(*)
                FROM packages
                WHERE user_id = :uid AND UPPER(TRIM(COALESCE(status, ''))) = 'ISSUED'
                """
            ),
            {"uid": user_id},
        )
        issued_count = int(result.scalar() or 0)

    for level, threshold in LOYALTY_LEVELS:
        if issued_count >= threshold:
            return level
    return "starter"


async def get_user_loyalty_card(user_id: int) -> dict:
    """
    Возвращает:
    - level: текущий уровень
    - issued_count: количество выданных посылок
    - next_level: следующий уровень или None
    - remaining_to_next: сколько выданных осталось до следующего уровня
    - current_discount: скидка уровня (%)
    """
    async with async_session() as session:
        result = await session.execute(
            text(
                """
                SELECT COUNT(*)
                FROM packages
                WHERE user_id = :uid AND UPPER(TRIM(COALESCE(status, ''))) = 'ISSUED'
                """
            ),
            {"uid": user_id},
        )
        issued_count = int(result.scalar() or 0)

    level = "starter"
    for lvl, threshold in LOYALTY_LEVELS:
        if issued_count >= threshold:
            level = lvl
            break

    ordered = [("starter", 0), ("bronze", 3), ("silver", 8), ("gold", 20)]
    next_level = None
    remaining = 0
    for lvl, threshold in ordered:
        if threshold > issued_count:
            next_level = lvl
            remaining = threshold - issued_count
            break

    return {
        "level": level,
        "issued_count": issued_count,
        "next_level": next_level,
        "remaining_to_next": remaining,
        "current_discount": float(LOYALTY_DISCOUNTS.get(level, 0.0)),
    }


def calculate_service_price(
    service_key: str,
    loyalty_level: str,
    declared_value: Optional[float] = None,
) -> tuple[float, float, float]:
    """
    Возвращает (base_price, discount_percent, final_price)
    """
    item = get_service_item(service_key)
    if not item:
        return 0.0, 0.0, 0.0

    if service_key == "insurance":
        base = max(
            float(item.insurance_min_price or 30.0),
            float((declared_value or 0.0) * float((item.insurance_percent or 2.0) / 100.0)),
        )
    else:
        base = float(item.base_price)

    discount = float(LOYALTY_DISCOUNTS.get(loyalty_level, 0.0))
    # Для страховки лимитируем скидку до 5%
    if service_key == "insurance":
        discount = min(discount, 5.0)
    final = round(base * (1 - discount / 100.0), 2)
    return round(base, 2), round(discount, 2), final


async def create_service_request(
    *,
    user_id: int,
    track_number: str,
    service_key: str,
    loyalty_level: str,
    base_price: float,
    discount_percent: float,
    final_price: float,
    declared_value: Optional[float],
    comment: Optional[str],
) -> int:
    async with async_session() as session:
        await ensure_service_requests_table(session)
        result = await session.execute(
            text(
                """
                INSERT INTO service_requests (
                    user_id,
                    track_number,
                    service_key,
                    declared_value,
                    base_price,
                    discount_percent,
                    final_price,
                    loyalty_level,
                    comment,
                    photo_report_required,
                    status
                )
                VALUES (
                    :user_id,
                    :track_number,
                    :service_key,
                    :declared_value,
                    :base_price,
                    :discount_percent,
                    :final_price,
                    :loyalty_level,
                    :comment,
                    TRUE,
                    'new'
                )
                RETURNING id
                """
            ),
            {
                "user_id": user_id,
                "track_number": track_number,
                "service_key": service_key,
                "declared_value": declared_value,
                "base_price": base_price,
                "discount_percent": discount_percent,
                "final_price": final_price,
                "loyalty_level": loyalty_level,
                "comment": comment,
            },
        )
        await session.commit()
        return int(result.scalar_one())


async def get_service_requests(limit: int = 30, status: Optional[str] = None) -> list[dict]:
    async with async_session() as session:
        await ensure_service_requests_table(session)
        where_sql = "WHERE status = :status" if status else ""
        result = await session.execute(
            text(
                f"""
                SELECT id, user_id, track_number, service_key, loyalty_level,
                       base_price, discount_percent, final_price, status, created_at
                FROM service_requests
                {where_sql}
                ORDER BY created_at DESC
                LIMIT :lim
                """
            ),
            {"status": status, "lim": limit} if status else {"lim": limit},
        )
        rows = result.fetchall()
        return [
            {
                "id": int(r.id),
                "user_id": int(r.user_id),
                "track_number": str(r.track_number),
                "service_key": str(r.service_key),
                "loyalty_level": str(r.loyalty_level),
                "base_price": float(r.base_price or 0),
                "discount_percent": float(r.discount_percent or 0),
                "final_price": float(r.final_price or 0),
                "status": str(r.status or "new"),
                "created_at": r.created_at,
            }
            for r in rows
        ]


async def get_admin_service_requests(limit: int = 80, status: Optional[str] = None) -> list[dict]:
    """Очередь заявок для Mini App: клиент, название услуги, комментарий."""
    async with async_session() as session:
        await ensure_service_requests_table(session)
        await session.commit()
        where_sql = "WHERE sr.status = :status" if status else ""
        result = await session.execute(
            text(
                f"""
                SELECT sr.id, sr.user_id, sr.track_number, sr.service_key, sr.loyalty_level,
                       sr.declared_value, sr.comment, sr.base_price, sr.discount_percent,
                       sr.final_price, sr.status, sr.created_at,
                       u.full_name, u.user_code, u.phone, u.language,
                       ads.name_ru, ads.name_tj, ads.name_uz
                FROM service_requests sr
                LEFT JOIN users u ON u.user_id = sr.user_id
                LEFT JOIN additional_services ads ON ads.service_key = sr.service_key
                {where_sql}
                ORDER BY sr.created_at DESC
                LIMIT :lim
                """
            ),
            {"status": status, "lim": limit} if status else {"lim": limit},
        )
        rows = result.fetchall()
        out: list[dict] = []
        for r in rows:
            m = r._mapping
            key = str(m["service_key"] or "")
            item = get_service_item(key)
            names = {
                "ru": (m.get("name_ru") or (item.title["ru"] if item else key)),
                "tj": (m.get("name_tj") or (item.title.get("tj") if item else key)),
                "uz": (m.get("name_uz") or (item.title.get("uz") if item else key)),
            }
            out.append(
                {
                    "id": int(m["id"]),
                    "user_id": int(m["user_id"]),
                    "track_number": str(m["track_number"]),
                    "service_key": key,
                    "service_name": names,
                    "loyalty_level": str(m["loyalty_level"] or "starter"),
                    "declared_value": float(m["declared_value"]) if m.get("declared_value") is not None else None,
                    "comment": m.get("comment"),
                    "base_price": float(m["base_price"] or 0),
                    "discount_percent": float(m["discount_percent"] or 0),
                    "final_price": float(m["final_price"] or 0),
                    "status": str(m["status"] or "new"),
                    "created_at": m.get("created_at"),
                    "full_name": m.get("full_name"),
                    "user_code": m.get("user_code"),
                    "phone": m.get("phone"),
                    "language": m.get("language") or "ru",
                }
            )
        return out


async def update_service_request_status(
    request_id: int,
    status: str,
    changed_by: Optional[int] = None,
) -> Optional[dict]:
    async with async_session() as session:
        await ensure_service_requests_table(session)
        old_row = (
            await session.execute(
                text("SELECT status FROM service_requests WHERE id = :rid"),
                {"rid": request_id},
            )
        ).first()
        old_status = str(old_row.status) if old_row else None
        result = await session.execute(
            text(
                """
                UPDATE service_requests
                SET status = :status, updated_at = NOW()
                WHERE id = :rid
                RETURNING id, user_id, track_number, service_key, final_price, status
                """
            ),
            {"status": status, "rid": request_id},
        )
        row = result.first()
        if row:
            await session.execute(
                text(
                    """
                    INSERT INTO service_request_status_log (request_id, old_status, new_status, changed_by)
                    VALUES (:rid, :old_status, :new_status, :changed_by)
                    """
                ),
                {
                    "rid": int(row.id),
                    "old_status": old_status,
                    "new_status": str(row.status),
                    "changed_by": changed_by,
                },
            )
        await session.commit()
        if not row:
            return None
        return {
            "id": int(row.id),
            "user_id": int(row.user_id),
            "track_number": str(row.track_number),
            "service_key": str(row.service_key),
            "final_price": float(row.final_price or 0),
            "status": str(row.status),
        }
