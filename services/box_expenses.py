"""Расходы на закрытый бокс.

Место — одна посылка в боксе. Ставки за место и за килограмм умножаются
на количество и вес. Внутренняя доставка и упаковка — суммы.
Международная логистика пишется после прибытия бокса на ПВЗ.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import text as sql_text

from database.db import async_session

_RATE = Decimal("0.0001")
_MONEY = Decimal("0.01")
_KG = Decimal("0.001")
_MAX = Decimal("1000000")
_EDITABLE = frozenset({"CLOSED", "IN_TRANSIT", "AT_PVZ"})

_CREATE = """
CREATE TABLE IF NOT EXISTS box_expenses (
    box_id INTEGER PRIMARY KEY REFERENCES boxes(id),
    rate_per_place NUMERIC(12,4) NOT NULL DEFAULT 0,
    rate_per_kg NUMERIC(12,4) NOT NULL DEFAULT 0,
    internal_delivery NUMERIC(12,2) NOT NULL DEFAULT 0,
    packaging NUMERIC(12,2) NOT NULL DEFAULT 0,
    international_logistics NUMERIC(12,2),
    updated_by BIGINT,
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
)
"""


class ExpenseInputError(ValueError):
    pass


def _status(raw) -> str:
    return (raw or "").strip().upper()


def _num(value, quantum: Decimal) -> Decimal:
    if value is None or value == "":
        return Decimal("0").quantize(quantum)
    try:
        raw = Decimal(str(value).replace(",", ".").strip() or "0")
    except InvalidOperation as exc:
        raise ExpenseInputError("Сумма должна быть числом") from exc
    if raw < 0:
        raise ExpenseInputError("Сумма не может быть отрицательной")
    if raw > _MAX:
        raise ExpenseInputError("Слишком большая сумма")
    return raw.quantize(quantum, rounding=ROUND_HALF_UP)


def _money(value: Decimal) -> Decimal:
    return value.quantize(_MONEY, rounding=ROUND_HALF_UP)


def _f(value: Decimal) -> float:
    return float(value)


def expense_view(
    *,
    places,
    weight_kg,
    status,
    rate_per_place=0,
    rate_per_kg=0,
    internal_delivery=0,
    packaging=0,
    international_logistics=None,
) -> dict:
    """Суммы по уже проверенным ставкам. Место — посылка в боксе."""
    count = max(0, int(places or 0))
    kg = _num(weight_kg, _KG)
    per_place = _num(rate_per_place, _RATE)
    per_kg = _num(rate_per_kg, _RATE)
    internal = _num(internal_delivery, _MONEY)
    pack = _num(packaging, _MONEY)
    places_sum = _money(Decimal(count) * per_place)
    kg_sum = _money(kg * per_kg)
    subtotal = _money(places_sum + kg_sum + internal + pack)
    intl = None
    if international_logistics is not None and international_logistics != "":
        intl = _num(international_logistics, _MONEY)
    total = _money(subtotal + intl) if intl is not None else subtotal
    opened = _status(status) == "AT_PVZ"
    return {
        "places": count,
        "weight_kg": _f(kg),
        "rate_per_place": _f(per_place),
        "rate_per_kg": _f(per_kg),
        "places_sum": _f(places_sum),
        "kg_sum": _f(kg_sum),
        "internal_delivery": _f(internal),
        "packaging": _f(pack),
        "international_logistics": None if intl is None else _f(intl),
        "international_open": opened,
        "subtotal": _f(subtotal),
        "total": _f(total),
    }


def rates_to_store(raw: dict, *, status: str, previous_international) -> dict:
    """Что записать в таблицу. До ПВЗ международную логистику не принимаем."""
    current = _status(status)
    if current not in _EDITABLE:
        raise ExpenseInputError("Расходы записываются на закрытый бокс")
    stored = {
        "rate_per_place": _num(raw.get("rate_per_place"), _RATE),
        "rate_per_kg": _num(raw.get("rate_per_kg"), _RATE),
        "internal_delivery": _num(raw.get("internal_delivery"), _MONEY),
        "packaging": _num(raw.get("packaging"), _MONEY),
    }
    if "international_logistics" not in raw:
        stored["international_logistics"] = previous_international
        return stored
    incoming = raw.get("international_logistics")
    if incoming is None or incoming == "":
        stored["international_logistics"] = None if current == "AT_PVZ" else previous_international
        return stored
    if current != "AT_PVZ":
        raise ExpenseInputError("Международную логистику можно записать после доставки на ПВЗ")
    stored["international_logistics"] = _num(incoming, _MONEY)
    return stored


async def ensure_box_expenses() -> None:
    async with async_session() as session:
        await session.execute(sql_text(_CREATE))
        await session.commit()


def _row_rates(row) -> dict:
    if row is None:
        return {
            "rate_per_place": 0,
            "rate_per_kg": 0,
            "internal_delivery": 0,
            "packaging": 0,
            "international_logistics": None,
        }
    return {
        "rate_per_place": row[0],
        "rate_per_kg": row[1],
        "internal_delivery": row[2],
        "packaging": row[3],
        "international_logistics": row[4],
    }


async def _load(box_id: int):
    async with async_session() as session:
        return (
            await session.execute(
                sql_text(
                    """
                    SELECT rate_per_place, rate_per_kg, internal_delivery,
                           packaging, international_logistics
                    FROM box_expenses
                    WHERE box_id = :id
                    """
                ),
                {"id": int(box_id)},
            )
        ).first()


async def expenses_for(box: dict) -> dict:
    await ensure_box_expenses()
    row = await _load(int(box["id"]))
    return expense_view(
        places=box.get("packages_count"),
        weight_kg=box.get("weight_kg"),
        status=box.get("status"),
        **_row_rates(row),
    )


async def save_box_expenses(box_id: int, raw: dict, updated_by: int | None) -> dict:
    from services.admin_boxes import get_box

    await ensure_box_expenses()
    box = await get_box(int(box_id))
    if not box:
        raise LookupError("Бокс не найден")
    previous = _row_rates(await _load(int(box_id)))["international_logistics"]
    stored = rates_to_store(raw, status=box["status"], previous_international=previous)
    async with async_session() as session:
        await session.execute(
            sql_text(
                """
                INSERT INTO box_expenses (
                    box_id, rate_per_place, rate_per_kg, internal_delivery,
                    packaging, international_logistics, updated_by, updated_at
                )
                VALUES (
                    :id, :rate_per_place, :rate_per_kg, :internal_delivery,
                    :packaging, :international_logistics, :updated_by, NOW()
                )
                ON CONFLICT (box_id) DO UPDATE SET
                    rate_per_place = EXCLUDED.rate_per_place,
                    rate_per_kg = EXCLUDED.rate_per_kg,
                    internal_delivery = EXCLUDED.internal_delivery,
                    packaging = EXCLUDED.packaging,
                    international_logistics = EXCLUDED.international_logistics,
                    updated_by = EXCLUDED.updated_by,
                    updated_at = NOW()
                """
            ),
            {
                "id": int(box_id),
                "rate_per_place": stored["rate_per_place"],
                "rate_per_kg": stored["rate_per_kg"],
                "internal_delivery": stored["internal_delivery"],
                "packaging": stored["packaging"],
                "international_logistics": stored["international_logistics"],
                "updated_by": updated_by,
            },
        )
        await session.commit()
    fresh = await get_box(int(box_id))
    return await expenses_for(fresh)
