"""Поставки: несколько закрытых боксов и общие расходы на вывоз."""
from __future__ import annotations

import os
from datetime import datetime

from sqlalchemy import text as sql_text

from database.db import async_session
from services.shipment_report import (
    ShipmentInputError,
    build_report_xlsx,
    check_boxes,
    normalize_shipment,
    present,
)

_SHIPMENTS = """
CREATE TABLE IF NOT EXISTS cargo_shipments (
    id SERIAL PRIMARY KEY,
    places INTEGER NOT NULL DEFAULT 0,
    rate_per_place NUMERIC(12,4) NOT NULL DEFAULT 0,
    weight_kg NUMERIC(12,3) NOT NULL DEFAULT 0,
    rate_per_kg NUMERIC(12,4) NOT NULL DEFAULT 0,
    internal_delivery NUMERIC(12,2) NOT NULL DEFAULT 0,
    local_cost NUMERIC(12,2),
    created_by BIGINT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
)
"""

_BOXES = """
CREATE TABLE IF NOT EXISTS cargo_shipment_boxes (
    shipment_id INTEGER NOT NULL REFERENCES cargo_shipments(id) ON DELETE CASCADE,
    box_id INTEGER NOT NULL REFERENCES boxes(id),
    PRIMARY KEY (shipment_id, box_id),
    UNIQUE (box_id)
)
"""

_EXTRAS = """
CREATE TABLE IF NOT EXISTS cargo_shipment_extras (
    id SERIAL PRIMARY KEY,
    shipment_id INTEGER NOT NULL REFERENCES cargo_shipments(id) ON DELETE CASCADE,
    title VARCHAR(80) NOT NULL,
    amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0
)
"""


async def ensure_shipments() -> None:
    async with async_session() as session:
        await session.execute(sql_text(_SHIPMENTS))
        await session.execute(sql_text(_BOXES))
        await session.execute(sql_text(_EXTRAS))
        await session.commit()


def _status(raw) -> str:
    return (raw or "").strip().upper()


async def _boxes_for(session, shipment_ids: list[int]) -> dict[int, list[dict]]:
    if not shipment_ids:
        return {}
    rows = (
        await session.execute(
            sql_text(
                """
                SELECT sb.shipment_id, b.id, b.box_code, b.status, p.name, p.code_prefix
                FROM cargo_shipment_boxes sb
                JOIN boxes b ON b.id = sb.box_id
                LEFT JOIN pvz p ON p.id = b.pvz_id
                WHERE sb.shipment_id = ANY(:ids)
                ORDER BY b.box_code
                """
            ),
            {"ids": shipment_ids},
        )
    ).fetchall()
    grouped: dict[int, list[dict]] = {}
    for row in rows:
        grouped.setdefault(int(row[0]), []).append({
            "id": int(row[1]),
            "box_code": row[2],
            "status": _status(row[3]),
            "pvz_name": row[4],
            "pvz_prefix": row[5],
        })
    return grouped


async def _extras_for(session, shipment_ids: list[int]) -> dict[int, list[dict]]:
    if not shipment_ids:
        return {}
    rows = (
        await session.execute(
            sql_text(
                """
                SELECT shipment_id, title, amount
                FROM cargo_shipment_extras
                WHERE shipment_id = ANY(:ids)
                ORDER BY sort_order, id
                """
            ),
            {"ids": shipment_ids},
        )
    ).fetchall()
    grouped: dict[int, list[dict]] = {}
    for row in rows:
        grouped.setdefault(int(row[0]), []).append({"title": row[1], "amount": row[2]})
    return grouped


def _record(row, boxes, extras) -> dict:
    return {
        "id": int(row[0]),
        "places": row[1],
        "rate_per_place": row[2],
        "weight_kg": row[3],
        "rate_per_kg": row[4],
        "internal_delivery": row[5],
        "local_cost": row[6],
        "created_at": row[7],
        "boxes": boxes,
        "extras": extras,
    }


async def list_shipments() -> list[dict]:
    await ensure_shipments()
    async with async_session() as session:
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, places, rate_per_place, weight_kg, rate_per_kg,
                           internal_delivery, local_cost, created_at
                    FROM cargo_shipments
                    ORDER BY id DESC
                    """
                )
            )
        ).fetchall()
        ids = [int(row[0]) for row in rows]
        boxes = await _boxes_for(session, ids)
        extras = await _extras_for(session, ids)
    return [present(_record(row, boxes.get(int(row[0]), []), extras.get(int(row[0]), []))) for row in rows]


async def get_shipment(shipment_id: int) -> dict | None:
    await ensure_shipments()
    async with async_session() as session:
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, places, rate_per_place, weight_kg, rate_per_kg,
                           internal_delivery, local_cost, created_at
                    FROM cargo_shipments
                    WHERE id = :id
                    """
                ),
                {"id": int(shipment_id)},
            )
        ).first()
        if not row:
            return None
        boxes = await _boxes_for(session, [int(shipment_id)])
        extras = await _extras_for(session, [int(shipment_id)])
    return present(_record(row, boxes.get(int(shipment_id), []), extras.get(int(shipment_id), [])))


async def pick_boxes(shipment_id: int | None = None) -> list[dict]:
    await ensure_shipments()
    async with async_session() as session:
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        b.id, b.box_code, b.status, p.name, p.code_prefix,
                        COUNT(pkg.id) AS packages_count,
                        COALESCE(SUM(pkg.weight), 0) AS weight_kg
                    FROM boxes b
                    LEFT JOIN pvz p ON p.id = b.pvz_id
                    LEFT JOIN packages pkg ON pkg.box_id = b.id
                    WHERE UPPER(TRIM(b.status)) IN ('CLOSED', 'IN_TRANSIT', 'AT_PVZ')
                      AND (
                        b.id NOT IN (SELECT box_id FROM cargo_shipment_boxes)
                        OR (CAST(:sid AS INTEGER) IS NOT NULL AND b.id IN (
                            SELECT box_id FROM cargo_shipment_boxes
                            WHERE shipment_id = CAST(:sid AS INTEGER)
                        ))
                      )
                    GROUP BY b.id, p.name, p.code_prefix
                    ORDER BY
                        CASE UPPER(TRIM(b.status))
                            WHEN 'CLOSED' THEN 0
                            WHEN 'IN_TRANSIT' THEN 1
                            ELSE 2
                        END,
                        b.id DESC
                    LIMIT 400
                    """
                ),
                {"sid": int(shipment_id) if shipment_id else None},
            )
        ).fetchall()
    return [
        {
            "id": int(row[0]),
            "box_code": row[1],
            "status": _status(row[2]),
            "pvz_name": row[3],
            "pvz_prefix": row[4],
            "packages_count": int(row[5] or 0),
            "weight_kg": float(row[6] or 0),
        }
        for row in rows
    ]


async def _load_box_rows(session, box_ids: list[int]) -> list[dict]:
    rows = (
        await session.execute(
            sql_text(
                """
                SELECT id, box_code, UPPER(TRIM(status))
                FROM boxes
                WHERE id = ANY(:ids)
                """
            ),
            {"ids": box_ids},
        )
    ).fetchall()
    return [{"id": int(row[0]), "box_code": row[1], "status": row[2]} for row in rows]


async def _taken_ids(session, box_ids: list[int], shipment_id: int | None) -> set[int]:
    rows = (
        await session.execute(
            sql_text(
                """
                SELECT box_id
                FROM cargo_shipment_boxes
                WHERE box_id = ANY(:ids)
                  AND (CAST(:sid AS INTEGER) IS NULL OR shipment_id <> CAST(:sid AS INTEGER))
                """
            ),
            {"ids": box_ids, "sid": shipment_id},
        )
    ).fetchall()
    return {int(row[0]) for row in rows}


async def _write_children(session, shipment_id: int, stored: dict) -> None:
    await session.execute(
        sql_text("DELETE FROM cargo_shipment_boxes WHERE shipment_id = :id"),
        {"id": shipment_id},
    )
    await session.execute(
        sql_text("DELETE FROM cargo_shipment_extras WHERE shipment_id = :id"),
        {"id": shipment_id},
    )
    for box_id in stored["box_ids"]:
        await session.execute(
            sql_text(
                """
                INSERT INTO cargo_shipment_boxes (shipment_id, box_id)
                VALUES (:shipment_id, :box_id)
                """
            ),
            {"shipment_id": shipment_id, "box_id": box_id},
        )
    for index, extra in enumerate(stored["extras"]):
        await session.execute(
            sql_text(
                """
                INSERT INTO cargo_shipment_extras (shipment_id, title, amount, sort_order)
                VALUES (:shipment_id, :title, :amount, :sort_order)
                """
            ),
            {
                "shipment_id": shipment_id,
                "title": extra["title"],
                "amount": extra["amount"],
                "sort_order": index,
            },
        )


async def save_shipment(raw: dict, updated_by: int | None, shipment_id: int | None = None) -> dict:
    stored = normalize_shipment(raw)
    await ensure_shipments()
    async with async_session() as session:
        if shipment_id is not None:
            exists = (
                await session.execute(
                    sql_text("SELECT id FROM cargo_shipments WHERE id = :id"),
                    {"id": int(shipment_id)},
                )
            ).first()
            if not exists:
                raise LookupError("Поставка не найдена")
        found = await _load_box_rows(session, stored["box_ids"])
        taken = await _taken_ids(session, stored["box_ids"], int(shipment_id) if shipment_id else None)
        check_boxes(found, stored["box_ids"], taken)
        params = {
            "places": stored["places"],
            "rate_per_place": stored["rate_per_place"],
            "weight_kg": stored["weight_kg"],
            "rate_per_kg": stored["rate_per_kg"],
            "internal_delivery": stored["internal_delivery"],
            "local_cost": stored["local_cost"],
            "updated_by": updated_by,
        }
        if shipment_id is None:
            shipment_id = int(
                (
                    await session.execute(
                        sql_text(
                            """
                            INSERT INTO cargo_shipments (
                                places, rate_per_place, weight_kg, rate_per_kg,
                                internal_delivery, local_cost, created_by
                            )
                            VALUES (
                                :places, :rate_per_place, :weight_kg, :rate_per_kg,
                                :internal_delivery, :local_cost, :updated_by
                            )
                            RETURNING id
                            """
                        ),
                        params,
                    )
                ).scalar()
            )
        else:
            params["id"] = int(shipment_id)
            await session.execute(
                sql_text(
                    """
                    UPDATE cargo_shipments
                    SET places = :places,
                        rate_per_place = :rate_per_place,
                        weight_kg = :weight_kg,
                        rate_per_kg = :rate_per_kg,
                        internal_delivery = :internal_delivery,
                        local_cost = :local_cost,
                        updated_at = NOW()
                    WHERE id = :id
                    """
                ),
                params,
            )
        await _write_children(session, int(shipment_id), stored)
        await session.commit()
    saved = await get_shipment(int(shipment_id))
    if not saved:
        raise LookupError("Поставка не найдена")
    return saved


async def delete_shipment(shipment_id: int) -> None:
    await ensure_shipments()
    async with async_session() as session:
        result = await session.execute(
            sql_text("DELETE FROM cargo_shipments WHERE id = :id"),
            {"id": int(shipment_id)},
        )
        await session.commit()
        if not result.rowcount:
            raise LookupError("Поставка не найдена")


async def write_report_file() -> str:
    shipments = await list_shipments()
    if not shipments:
        raise ShipmentInputError("Нет поставок для отчёта")
    # list_shipments already returns presented dicts; build_report presents again.
    # present() is idempotent on its own output.
    blob = build_report_xlsx(list(reversed(shipments)))
    folder = "exports"
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    path = os.path.join(folder, f"поставки_{stamp}.xlsx")
    with open(path, "wb") as handle:
        handle.write(blob)
    return path
