"""Админские операции с боксами склада Иу (как WorkerBot / сайт)."""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import text as sql_text

from database.db import async_session
from services.admin_packages import find_open_box_for_pvz, find_or_create_open_box_for_pvz

logger = logging.getLogger(__name__)

_BOX_STATUSES = ("OPEN", "CLOSED", "IN_TRANSIT", "AT_PVZ")


def _iso(dt):
    if dt is None:
        return None
    if hasattr(dt, "isoformat"):
        return dt.isoformat()
    return str(dt)


def _status(raw) -> str:
    return (raw or "").strip().upper()


def _box_row(row) -> dict:
    return {
        "id": int(row[0]),
        "box_code": row[1],
        "status": _status(row[2]),
        "pvz_id": int(row[3]) if row[3] is not None else None,
        "created_at": _iso(row[4]) if len(row) > 4 else None,
        "updated_at": _iso(row[5]) if len(row) > 5 else None,
        "pvz_name": row[6] if len(row) > 6 else None,
        "pvz_prefix": row[7] if len(row) > 7 else None,
        "packages_count": int(row[8] or 0) if len(row) > 8 else 0,
        "weight_kg": float(row[9] or 0) if len(row) > 9 else 0,
        "packages_from": _iso(row[10]) if len(row) > 10 else None,
        "packages_to": _iso(row[11]) if len(row) > 11 else None,
    }


async def list_pvz() -> list[dict]:
    async with async_session() as session:
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, name, code_prefix
                    FROM pvz
                    WHERE COALESCE(is_active, TRUE)
                    ORDER BY id
                    """
                )
            )
        ).fetchall()
    return [
        {
            "id": int(r[0]),
            "name": r[1],
            "code_prefix": r[2],
        }
        for r in rows
    ]


async def list_boxes(
    status: Optional[str] = "OPEN",
    pvz_id: Optional[int] = None,
    q: Optional[str] = None,
    limit: int = 80,
) -> list[dict]:
    limit = max(1, min(int(limit or 80), 150))
    where = ["TRUE"]
    params: dict = {"lim": limit}

    term = (q or "").strip()
    if term:
        where.append("b.box_code ILIKE :q")
        params["q"] = f"%{term}%"
    else:
        st = _status(status)
        if st and st != "ALL" and st in _BOX_STATUSES:
            where.append("UPPER(TRIM(b.status)) = :st")
            params["st"] = st

    if pvz_id:
        where.append("b.pvz_id = :pvz_id")
        params["pvz_id"] = int(pvz_id)

    sql = f"""
        SELECT
            b.id, b.box_code, b.status, b.pvz_id, b.created_at, b.updated_at,
            p.name, p.code_prefix,
            COUNT(pkg.id) AS packages_count,
            COALESCE(SUM(pkg.weight), 0) AS weight_kg,
            MIN(COALESCE(bi.added_at, pkg.created_at)) AS packages_from,
            MAX(COALESCE(bi.added_at, pkg.created_at)) AS packages_to
        FROM boxes b
        LEFT JOIN pvz p ON p.id = b.pvz_id
        LEFT JOIN packages pkg ON pkg.box_id = b.id
        LEFT JOIN box_items bi ON bi.box_id = b.id AND bi.package_id = pkg.id
        WHERE {' AND '.join(where)}
        GROUP BY b.id, p.name, p.code_prefix
        ORDER BY b.id DESC
        LIMIT :lim
    """
    async with async_session() as session:
        rows = (await session.execute(sql_text(sql), params)).fetchall()
    return [_box_row(r) for r in rows]


async def get_box(box_id: int) -> Optional[dict]:
    async with async_session() as session:
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        b.id, b.box_code, b.status, b.pvz_id, b.created_at, b.updated_at,
                        p.name, p.code_prefix,
                        COUNT(pkg.id) AS packages_count,
                        COALESCE(SUM(pkg.weight), 0) AS weight_kg,
                        MIN(COALESCE(bi.added_at, pkg.created_at)) AS packages_from,
                        MAX(COALESCE(bi.added_at, pkg.created_at)) AS packages_to
                    FROM boxes b
                    LEFT JOIN pvz p ON p.id = b.pvz_id
                    LEFT JOIN packages pkg ON pkg.box_id = b.id
                    LEFT JOIN box_items bi ON bi.box_id = b.id AND bi.package_id = pkg.id
                    WHERE b.id = :id
                    GROUP BY b.id, p.name, p.code_prefix
                    """
                ),
                {"id": int(box_id)},
            )
        ).first()
        if not row:
            return None

        pkgs = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        pkg.id, pkg.track_number, pkg.status, pkg.description,
                        pkg.created_at, pkg.weight, pkg.user_id,
                        u.full_name, u.user_code, u.phone
                    FROM packages pkg
                    LEFT JOIN users u ON u.user_id = pkg.user_id
                    WHERE pkg.box_id = :id
                    ORDER BY pkg.id DESC
                    """
                ),
                {"id": int(box_id)},
            )
        ).fetchall()

    box = _box_row(row)
    box["packages"] = [
        {
            "id": int(p[0]),
            "track_number": p[1],
            "status": _status(p[2]),
            "description": p[3],
            "created_at": _iso(p[4]),
            "weight": float(p[5]) if p[5] is not None else None,
            "user_id": int(p[6]) if p[6] is not None else None,
            "full_name": p[7],
            "user_code": p[8],
            "phone": p[9],
        }
        for p in pkgs
    ]
    return box


async def open_box_for_pvz(pvz_id: int) -> dict:
    pvz_id = int(pvz_id)
    async with async_session() as session:
        pvz = (
            await session.execute(
                sql_text("SELECT id, name, code_prefix FROM pvz WHERE id = :id"),
                {"id": pvz_id},
            )
        ).first()
        if not pvz:
            return {"success": False, "message": "ПВЗ не найден"}
        if not (pvz[2] and str(pvz[2]).strip()):
            return {"success": False, "message": "У ПВЗ нет code_prefix — нельзя открыть бокс"}

        existing_id = await find_open_box_for_pvz(pvz_id, session)
        box_id = await find_or_create_open_box_for_pvz(pvz_id, session)
        await session.commit()

    detail = await get_box(box_id)
    already = existing_id is not None
    logger.info("admin open box pvz=%s box=%s already=%s", pvz_id, box_id, already)
    return {
        "success": True,
        "already_open": already,
        "box": detail,
        "message": (
            f"Уже открыт {detail.get('box_code')}"
            if already
            else f"Открыт {detail.get('box_code')}"
        ),
    }


async def close_box(box_id: int) -> dict:
    box_id = int(box_id)
    async with async_session() as session:
        row = (
            await session.execute(
                sql_text("SELECT id, box_code, status FROM boxes WHERE id = :id"),
                {"id": box_id},
            )
        ).first()
        if not row:
            return {"success": False, "message": "Бокс не найден"}
        if _status(row[2]) != "OPEN":
            return {"success": False, "message": f"Закрыть можно только OPEN (сейчас {row[2]})"}

        await session.execute(
            sql_text(
                """
                UPDATE boxes
                SET status = 'CLOSED', updated_at = NOW()
                WHERE id = :id
                """
            ),
            {"id": box_id},
        )
        await session.commit()

    logger.info("admin close box %s %s", box_id, row[1])
    return {"success": True, "box": await get_box(box_id), "message": f"Закрыт {row[1]}"}


async def dispatch_box(box_id: int) -> dict:
    box_id = int(box_id)
    async with async_session() as session:
        row = (
            await session.execute(
                sql_text("SELECT id, box_code, status FROM boxes WHERE id = :id"),
                {"id": box_id},
            )
        ).first()
        if not row:
            return {"success": False, "message": "Бокс не найден"}
        if _status(row[2]) != "CLOSED":
            return {"success": False, "message": f"Отгрузить можно только CLOSED (сейчас {row[2]})"}

        await session.execute(
            sql_text(
                """
                UPDATE boxes
                SET status = 'IN_TRANSIT', updated_at = NOW()
                WHERE id = :id
                """
            ),
            {"id": box_id},
        )
        updated = await session.execute(
            sql_text(
                """
                UPDATE packages
                SET status = 'IN_TRANSIT',
                    last_notified_status = NULL,
                    updated_at = NOW()
                WHERE box_id = :id
                """
            ),
            {"id": box_id},
        )
        await session.commit()
        count = updated.rowcount or 0

    logger.info("admin dispatch box %s %s pkgs=%s", box_id, row[1], count)
    return {
        "success": True,
        "packages_count": int(count),
        "box": await get_box(box_id),
        "message": f"Отгружен {row[1]} ({count} посылок)",
    }
