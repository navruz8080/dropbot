"""Админские операции ПВЗ: приём бокса, полка, выдача."""
from __future__ import annotations

import logging
from decimal import ROUND_DOWN, Decimal
from typing import Optional

from sqlalchemy import text as sql_text

from database.db import async_session
from services.admin_packages import normalize_track_number

logger = logging.getLogger(__name__)


def _iso(dt):
    if dt is None:
        return None
    if hasattr(dt, "isoformat"):
        return dt.isoformat()
    return str(dt)


def _status(raw) -> str:
    return (raw or "").strip().upper()


def _num(v) -> float:
    if v is None:
        return 0.0
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _pvz_ok(pkg_pvz, shelf_pvz, user_pvz, pvz_id: int) -> bool:
    """ПВЗ посылки, полки или (если pvz_id пуст) ПВЗ клиента."""
    pvz_id = int(pvz_id)
    if int(pkg_pvz or 0) == pvz_id:
        return True
    if int(shelf_pvz or 0) == pvz_id:
        return True
    return not pkg_pvz and int(user_pvz or 0) == pvz_id


def _pkg(row) -> dict:
    return {
        "id": int(row[0]),
        "track_number": row[1],
        "status": _status(row[2]),
        "description": row[3],
        "weight": _num(row[4]) if row[4] is not None else None,
        "shelf_id": int(row[5]) if len(row) > 5 and row[5] is not None else None,
        "shelf_name": row[6] if len(row) > 6 else None,
        "user_id": int(row[7]) if len(row) > 7 and row[7] is not None else None,
        "full_name": row[8] if len(row) > 8 else None,
        "user_code": row[9] if len(row) > 9 else None,
        "phone": row[10] if len(row) > 10 else None,
        "box_code": row[11] if len(row) > 11 else None,
    }


async def _ensure_pvz(session, pvz_id: int) -> Optional[tuple]:
    return (
        await session.execute(
            sql_text("SELECT id, name, code_prefix FROM pvz WHERE id = :id"),
            {"id": int(pvz_id)},
        )
    ).first()


async def in_transit_boxes(pvz_id: int) -> list[dict]:
    async with async_session() as session:
        if not await _ensure_pvz(session, pvz_id):
            return []
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        b.id, b.box_code, b.status, b.created_at,
                        COUNT(pkg.id) AS packages_count,
                        MIN(COALESCE(bi.added_at, pkg.created_at)) AS packages_from,
                        MAX(COALESCE(bi.added_at, pkg.created_at)) AS packages_to
                    FROM boxes b
                    LEFT JOIN packages pkg ON pkg.box_id = b.id
                    LEFT JOIN box_items bi ON bi.box_id = b.id AND bi.package_id = pkg.id
                    WHERE b.pvz_id = :pvz
                      AND UPPER(TRIM(b.status)) = 'IN_TRANSIT'
                    GROUP BY b.id
                    ORDER BY b.id DESC
                    """
                ),
                {"pvz": int(pvz_id)},
            )
        ).fetchall()
    return [
        {
            "id": int(r[0]),
            "box_code": r[1],
            "status": _status(r[2]),
            "created_at": _iso(r[3]),
            "packages_count": int(r[4] or 0),
            "packages_from": _iso(r[5]) if len(r) > 5 else None,
            "packages_to": _iso(r[6]) if len(r) > 6 else None,
        }
        for r in rows
    ]


async def in_stock_boxes(pvz_id: int) -> list[dict]:
    """Боксы на ПВЗ (AT_PVZ) с посылками, которые ещё не сняты на полку."""
    async with async_session() as session:
        if not await _ensure_pvz(session, pvz_id):
            return []
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        b.id, b.box_code, b.status, b.created_at,
                        COUNT(pkg.id) AS total_count,
                        COUNT(pkg.id) FILTER (WHERE pkg.shelf_id IS NOT NULL) AS sorted_count,
                        MIN(COALESCE(bi.added_at, pkg.created_at)) AS packages_from,
                        MAX(COALESCE(bi.added_at, pkg.created_at)) AS packages_to
                    FROM boxes b
                    LEFT JOIN packages pkg ON pkg.box_id = b.id
                    LEFT JOIN box_items bi ON bi.box_id = b.id AND bi.package_id = pkg.id
                    WHERE b.pvz_id = :pvz
                      AND UPPER(TRIM(b.status)) = 'AT_PVZ'
                    GROUP BY b.id
                    HAVING COUNT(pkg.id) > 0
                    ORDER BY b.id DESC
                    """
                ),
                {"pvz": int(pvz_id)},
            )
        ).fetchall()
    out = []
    for r in rows:
        total = int(r[4] or 0)
        sorted_n = int(r[5] or 0)
        unsorted = total - sorted_n
        if unsorted <= 0:
            continue
        out.append({
            "id": int(r[0]),
            "box_code": r[1],
            "status": _status(r[2]),
            "created_at": _iso(r[3]),
            "packages_count": unsorted,
            "total_count": total,
            "sorted_count": sorted_n,
            "packages_from": _iso(r[6]) if len(r) > 6 else None,
            "packages_to": _iso(r[7]) if len(r) > 7 else None,
        })
    return out


async def accept_box(pvz_id: int, box_id: int) -> dict:
    pvz_id, box_id = int(pvz_id), int(box_id)
    async with async_session() as session:
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, box_code, status, pvz_id
                    FROM boxes WHERE id = :id
                    """
                ),
                {"id": box_id},
            )
        ).first()
        if not row:
            return {"success": False, "message": "Бокс не найден"}
        if int(row[3] or 0) != pvz_id:
            return {"success": False, "message": "Бокс не для этого ПВЗ"}
        if _status(row[2]) != "IN_TRANSIT":
            return {"success": False, "message": f"Принять можно только IN_TRANSIT (сейчас {row[2]})"}

        await session.execute(
            sql_text(
                """
                UPDATE boxes
                SET status = 'AT_PVZ', updated_at = NOW()
                WHERE id = :id
                """
            ),
            {"id": box_id},
        )
        upd = await session.execute(
            sql_text(
                """
                UPDATE packages
                SET status = 'AT_PVZ',
                    pvz_id = :pvz,
                    last_notified_status = NULL,
                    updated_at = NOW()
                WHERE box_id = :id
                """
            ),
            {"id": box_id, "pvz": pvz_id},
        )
        await session.commit()
        count = int(upd.rowcount or 0)

    logger.info("admin pvz accept box %s pvz=%s pkgs=%s", box_id, pvz_id, count)
    return {
        "success": True,
        "box_code": row[1],
        "packages_count": count,
        "message": f"Принят {row[1]} ({count} посылок)",
    }


async def list_packages(pvz_id: int, status: Optional[str] = None, q: Optional[str] = None) -> list[dict]:
    where = ["pkg.pvz_id = :pvz"]
    params: dict = {"pvz": int(pvz_id)}
    st = _status(status)
    if st in ("AT_PVZ", "READY_FOR_PICKUP"):
        where.append("UPPER(TRIM(pkg.status)) = :st")
        params["st"] = st
    else:
        where.append("UPPER(TRIM(pkg.status)) IN ('AT_PVZ', 'READY_FOR_PICKUP')")

    term = (q or "").strip()
    if term:
        where.append(
            """
            (
              pkg.track_number ILIKE :q
              OR COALESCE(u.full_name, '') ILIKE :q
              OR COALESCE(u.user_code, '') ILIKE :q
              OR COALESCE(u.phone, '') ILIKE :q
            )
            """
        )
        params["q"] = f"%{term}%"

    sql = f"""
        SELECT
            pkg.id, pkg.track_number, pkg.status, pkg.description, pkg.weight,
            pkg.shelf_id, s.name, pkg.user_id, u.full_name, u.user_code, u.phone,
            b.box_code
        FROM packages pkg
        LEFT JOIN shelves s ON s.id = pkg.shelf_id
        LEFT JOIN users u ON u.user_id = pkg.user_id
        LEFT JOIN boxes b ON b.id = pkg.box_id
        WHERE {' AND '.join(where)}
        ORDER BY pkg.updated_at DESC NULLS LAST, pkg.id DESC
        LIMIT 150
    """
    async with async_session() as session:
        rows = (await session.execute(sql_text(sql), params)).fetchall()
    return [_pkg(r) for r in rows]


async def ensure_shelves(pvz_id: int) -> list[dict]:
    pvz_id = int(pvz_id)
    async with async_session() as session:
        if not await _ensure_pvz(session, pvz_id):
            return []
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT s.id, s.name, s.position,
                           COUNT(pkg.id) FILTER (
                             WHERE UPPER(TRIM(COALESCE(pkg.status, ''))) <> 'ISSUED'
                           ) AS cnt
                    FROM shelves s
                    LEFT JOIN packages pkg ON pkg.shelf_id = s.id
                    WHERE s.pvz_id = :pvz
                    GROUP BY s.id
                    ORDER BY s.position ASC, s.id ASC
                    """
                ),
                {"pvz": pvz_id},
            )
        ).fetchall()
        if not rows:
            pos = 1
            for row_letter in ("A", "B"):
                for i in range(1, 11):
                    await session.execute(
                        sql_text(
                            """
                            INSERT INTO shelves (pvz_id, name, position)
                            VALUES (:pvz, :name, :pos)
                            """
                        ),
                        {"pvz": pvz_id, "name": f"{row_letter}{i}", "pos": pos},
                    )
                    pos += 1
            await session.commit()
            rows = (
                await session.execute(
                    sql_text(
                        """
                        SELECT s.id, s.name, s.position, 0 AS cnt
                        FROM shelves s
                        WHERE s.pvz_id = :pvz
                        ORDER BY s.position ASC, s.id ASC
                        """
                    ),
                    {"pvz": pvz_id},
                )
            ).fetchall()

    return [
        {
            "id": int(r[0]),
            "name": r[1],
            "position": int(r[2] or 0),
            "packages_count": int(r[3] or 0),
        }
        for r in rows
    ]


async def scan_for_sort(pvz_id: int, track: str, box_id: Optional[int] = None) -> dict:
    track = normalize_track_number(track)
    pvz_id = int(pvz_id)
    if len(track) < 3:
        return {"success": False, "message": "Трек слишком короткий"}
    async with async_session() as session:
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        pkg.id, pkg.track_number, pkg.status, pkg.description, pkg.weight,
                        pkg.shelf_id, s.name, pkg.user_id, u.full_name, u.user_code, u.phone,
                        b.box_code, pkg.pvz_id, pkg.box_id, b.pvz_id
                    FROM packages pkg
                    LEFT JOIN shelves s ON s.id = pkg.shelf_id
                    LEFT JOIN users u ON u.user_id = pkg.user_id
                    LEFT JOIN boxes b ON b.id = pkg.box_id
                    WHERE regexp_replace(upper(trim(COALESCE(pkg.track_number, ''))), '\\s+', '', 'g') = :t
                    LIMIT 1
                    """
                ),
                {"t": track},
            )
        ).first()
        if not row:
            return {"success": False, "message": "Посылка не найдена"}
        pkg_pvz = int(row[12] or 0)
        pkg_box = int(row[13]) if row[13] is not None else None
        box_pvz = int(row[14] or 0) if len(row) > 14 and row[14] is not None else 0
        if box_id:
            box_id = int(box_id)
            box = (
                await session.execute(
                    sql_text("SELECT id, pvz_id FROM boxes WHERE id = :id"),
                    {"id": box_id},
                )
            ).first()
            if not box or int(box[1] or 0) != pvz_id:
                return {"success": False, "message": "Бокс не этого ПВЗ"}
            if pkg_box != box_id:
                return {"success": False, "message": "Посылка не из этого бокса"}
        elif pkg_pvz != pvz_id and box_pvz != pvz_id:
            return {"success": False, "message": "Посылка не этого ПВЗ"}
    if _status(row[2]) != "AT_PVZ":
        return {"success": False, "message": f"На полку — только «прибыл в ПВЗ» (сейчас {row[2]})"}
    if row[5] is not None:
        return {"success": False, "message": f"Уже на полке {row[6] or row[5]}"}
    pkg = _pkg(row)
    pkg["client"] = await _sort_client_info(pvz_id, pkg.get("user_id"), pkg_box, pkg)
    return {"success": True, "package": pkg}


async def _sort_client_info(pvz_id: int, user_id: Optional[int], box_id: Optional[int], pkg: dict) -> Optional[dict]:
    """Сколько у клиента посылок к разбору и где его посылки уже стоят на полках."""
    if not user_id:
        return None
    async with async_session() as session:
        counts = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE pkg.box_id = CAST(:box AS INTEGER)) AS box_total,
                        COUNT(*) FILTER (
                            WHERE pkg.box_id = CAST(:box AS INTEGER)
                              AND pkg.shelf_id IS NULL
                              AND UPPER(TRIM(COALESCE(pkg.status, ''))) = 'AT_PVZ'
                        ) AS box_left,
                        COUNT(*) FILTER (
                            WHERE pkg.shelf_id IS NULL
                              AND UPPER(TRIM(COALESCE(pkg.status, ''))) = 'AT_PVZ'
                              AND (pkg.pvz_id = :pvz OR b.pvz_id = :pvz)
                        ) AS pvz_left
                    FROM packages pkg
                    LEFT JOIN boxes b ON b.id = pkg.box_id
                    WHERE pkg.user_id = :uid
                    """
                ),
                {"uid": int(user_id), "box": box_id, "pvz": int(pvz_id)},
            )
        ).first()
        shelf_rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT s.id, s.name, COUNT(pkg.id) AS cnt
                    FROM packages pkg
                    JOIN shelves s ON s.id = pkg.shelf_id
                    WHERE pkg.user_id = :uid
                      AND s.pvz_id = :pvz
                      AND UPPER(TRIM(COALESCE(pkg.status, ''))) NOT IN ('ISSUED', 'CLOSED', 'CANCELED')
                    GROUP BY s.id, s.name, s.position
                    ORDER BY cnt DESC, s.position ASC
                    """
                ),
                {"uid": int(user_id), "pvz": int(pvz_id)},
            )
        ).fetchall()
    return {
        "user_id": int(user_id),
        "user_code": pkg.get("user_code"),
        "full_name": pkg.get("full_name"),
        "box_total": int(counts[0] or 0) if counts else 0,
        "box_left": int(counts[1] or 0) if counts else 0,
        "pvz_left": int(counts[2] or 0) if counts else 0,
        "shelves": [
            {"id": int(r[0]), "name": r[1], "count": int(r[2] or 0)} for r in shelf_rows
        ],
    }


async def put_on_shelf(pvz_id: int, package_id: int, shelf_id: int) -> dict:
    pvz_id, package_id, shelf_id = int(pvz_id), int(package_id), int(shelf_id)
    async with async_session() as session:
        shelf = (
            await session.execute(
                sql_text("SELECT id, name, pvz_id FROM shelves WHERE id = :id"),
                {"id": shelf_id},
            )
        ).first()
        if not shelf:
            return {"success": False, "message": "Полка не найдена"}
        if int(shelf[2]) != pvz_id:
            return {"success": False, "message": "Полка не этого ПВЗ"}

        pkg = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, track_number, status, pvz_id, shelf_id
                    FROM packages WHERE id = :id
                    """
                ),
                {"id": package_id},
            )
        ).first()
        if not pkg:
            return {"success": False, "message": "Посылка не найдена"}
        if int(pkg[3] or 0) != pvz_id:
            return {"success": False, "message": "Посылка не этого ПВЗ"}
        if _status(pkg[2]) != "AT_PVZ":
            return {"success": False, "message": f"На полку — только AT_PVZ (сейчас {pkg[2]})"}

        await session.execute(
            sql_text(
                """
                UPDATE packages
                SET shelf_id = :sid,
                    box_id = NULL,
                    status = 'READY_FOR_PICKUP',
                    last_notified_status = NULL,
                    updated_at = NOW()
                WHERE id = :id
                """
            ),
            {"sid": shelf_id, "id": package_id},
        )
        await session.commit()

    logger.info("admin pvz shelf pkg=%s shelf=%s pvz=%s", package_id, shelf[1], pvz_id)
    return {
        "success": True,
        "track_number": pkg[1],
        "shelf_name": shelf[1],
        "message": f"{pkg[1]} → полка {shelf[1]}",
    }


async def put_on_shelf_batch(pvz_id: int, package_ids: list, shelf_id: int) -> dict:
    """Ставит пачку отсканированных посылок на одну полку."""
    pvz_id, shelf_id = int(pvz_id), int(shelf_id)
    ids = []
    seen = set()
    for raw in package_ids or []:
        pid = int(raw or 0)
        if pid <= 0 or pid in seen:
            continue
        seen.add(pid)
        ids.append(pid)
    if not ids:
        return {"success": False, "message": "Нет посылок для полки"}

    placed = []
    async with async_session() as session:
        try:
            shelf = (
                await session.execute(
                    sql_text("SELECT id, name, pvz_id FROM shelves WHERE id = :id"),
                    {"id": shelf_id},
                )
            ).first()
            if not shelf:
                return {"success": False, "message": "Полка не найдена"}
            if int(shelf[2]) != pvz_id:
                return {"success": False, "message": "Полка не этого ПВЗ"}

            for pid in ids:
                pkg = (
                    await session.execute(
                        sql_text(
                            """
                            SELECT id, track_number, status, pvz_id, shelf_id
                            FROM packages WHERE id = :id
                            """
                        ),
                        {"id": pid},
                    )
                ).first()
                if not pkg:
                    await session.rollback()
                    return {"success": False, "message": f"Посылка #{pid} не найдена"}
                if int(pkg[3] or 0) != pvz_id:
                    await session.rollback()
                    return {"success": False, "message": f"{pkg[1]} не этого ПВЗ"}
                if _status(pkg[2]) != "AT_PVZ":
                    await session.rollback()
                    return {"success": False, "message": f"{pkg[1]} — не «прибыл в ПВЗ» ({pkg[2]})"}
                await session.execute(
                    sql_text(
                        """
                        UPDATE packages
                        SET shelf_id = :sid,
                            box_id = NULL,
                            status = 'READY_FOR_PICKUP',
                            last_notified_status = NULL,
                            updated_at = NOW()
                        WHERE id = :id
                        """
                    ),
                    {"sid": shelf_id, "id": pid},
                )
                placed.append({"package_id": pid, "track_number": pkg[1]})
            await session.commit()
        except Exception as e:
            await session.rollback()
            return {"success": False, "message": f"Не удалось поставить на полку: {e}"}

    n = len(placed)
    logger.info("admin pvz shelf batch n=%s shelf=%s pvz=%s", n, shelf[1], pvz_id)
    return {
        "success": True,
        "placed_count": n,
        "shelf_name": shelf[1],
        "packages": placed,
        "message": f"На полке {shelf[1]}: {n} пос.",
    }


async def user_for_issue(pvz_id: int, user_id: int) -> dict:
    user_id = int(user_id)
    async with async_session() as session:
        u = (
            await session.execute(
                sql_text(
                    """
                    SELECT user_id, full_name, phone, user_code, bonus_balance
                    FROM users WHERE user_id = :uid
                    """
                ),
                {"uid": user_id},
            )
        ).first()
        if not u:
            return {"success": False, "message": "Пользователь не найден"}

        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        pkg.id, pkg.track_number, pkg.status, pkg.description, pkg.weight,
                        pkg.shelf_id, s.name, pkg.user_id, u.full_name, u.user_code, u.phone,
                        b.box_code
                    FROM packages pkg
                    LEFT JOIN shelves s ON s.id = pkg.shelf_id
                    LEFT JOIN users u ON u.user_id = pkg.user_id
                    LEFT JOIN boxes b ON b.id = pkg.box_id
                    WHERE pkg.user_id = :uid
                      AND (
                        pkg.pvz_id = :pvz
                        OR s.pvz_id = :pvz
                        OR (pkg.pvz_id IS NULL AND u.pvz_id = :pvz)
                      )
                      AND UPPER(TRIM(pkg.status)) IN ('AT_PVZ', 'READY_FOR_PICKUP')
                    ORDER BY pkg.id DESC
                    """
                ),
                {"uid": user_id, "pvz": int(pvz_id)},
            )
        ).fetchall()

    packages = [_pkg(r) for r in rows]
    ready = [p for p in packages if p["status"] == "READY_FOR_PICKUP"]
    waiting = [p for p in packages if p["status"] == "AT_PVZ"]
    return {
        "success": True,
        "user": {
            "user_id": int(u[0]),
            "full_name": u[1],
            "phone": u[2],
            "user_code": u[3],
            "bonus_balance": _num(u[4]),
        },
        "ready": ready,
        "waiting": waiting,
    }


async def set_weight(pvz_id: int, package_id: int, weight: float) -> dict:
    w = Decimal(str(weight))
    if w <= 0:
        return {"success": False, "message": "Вес должен быть больше нуля"}
    async with async_session() as session:
        pkg = (
            await session.execute(
                sql_text(
                    """
                    SELECT pkg.id, pkg.track_number, pkg.pvz_id, s.pvz_id, u.pvz_id
                    FROM packages pkg
                    LEFT JOIN shelves s ON s.id = pkg.shelf_id
                    LEFT JOIN users u ON u.user_id = pkg.user_id
                    WHERE pkg.id = :id
                    """
                ),
                {"id": int(package_id)},
            )
        ).first()
        if not pkg:
            return {"success": False, "message": "Посылка не найдена"}
        if not _pvz_ok(pkg[2], pkg[3], pkg[4], pvz_id):
            return {"success": False, "message": "Посылка не этого ПВЗ"}
        await session.execute(
            sql_text("UPDATE packages SET weight = :w, updated_at = NOW() WHERE id = :id"),
            {"w": float(w), "id": int(package_id)},
        )
        await session.commit()
    return {
        "success": True,
        "track_number": pkg[1],
        "weight": float(w),
        "message": f"Вес {float(w)} кг",
    }


async def issue_package(pvz_id: int, package_id: int, bonus_debit_kg: float = 0) -> dict:
    pvz_id, package_id = int(pvz_id), int(package_id)
    requested = Decimal(str(bonus_debit_kg or 0))
    async with async_session() as session:
        await session.execute(
            sql_text(
                """
                ALTER TABLE packages
                ADD COLUMN IF NOT EXISTS bonus_debited_kg NUMERIC(10, 2) DEFAULT 0
                """
            )
        )
        pkg = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        pkg.id, pkg.track_number, pkg.status, pkg.weight, pkg.shelf_id,
                        pkg.user_id, pkg.pvz_id, s.pvz_id, s.name,
                        COALESCE(pkg.bonus_debited_kg, 0),
                        u.pvz_id
                    FROM packages pkg
                    LEFT JOIN shelves s ON s.id = pkg.shelf_id
                    LEFT JOIN users u ON u.user_id = pkg.user_id
                    WHERE pkg.id = :id
                    """
                ),
                {"id": package_id},
            )
        ).first()
        if not pkg:
            return {"success": False, "message": "Посылка не найдена"}
        if _status(pkg[2]) == "ISSUED":
            return {"success": False, "message": "Посылка уже выдана"}
        if _status(pkg[2]) != "READY_FOR_PICKUP":
            return {"success": False, "message": "Выдать можно только статус «К выдаче»"}
        if not _pvz_ok(pkg[6], pkg[7], pkg[10] if len(pkg) > 10 else None, pvz_id):
            return {"success": False, "message": "Посылка не этого ПВЗ"}
        weight = Decimal(str(pkg[3] or 0))
        if weight <= 0:
            return {"success": False, "message": "Сначала укажите вес"}

        debit = Decimal("0")
        existing_debit = Decimal(str(pkg[9] or 0))
        if requested > 0 and existing_debit <= 0 and pkg[5]:
            bal_row = (
                await session.execute(
                    sql_text("SELECT COALESCE(bonus_balance, 0) FROM users WHERE user_id = :uid"),
                    {"uid": int(pkg[5])},
                )
            ).first()
            balance = Decimal(str(bal_row[0] if bal_row else 0))
            debit = min(requested, balance, weight)
            if debit > 0:
                from services.bonus_lots import debit as debit_lots

                taken = await debit_lots(session, int(pkg[5]), float(debit))
                debit = Decimal(str(taken))
                await session.execute(
                    sql_text(
                        """
                        UPDATE packages SET bonus_debited_kg = :d WHERE id = :id
                        """
                    ),
                    {"d": float(debit), "id": package_id},
                )

        await session.execute(
            sql_text(
                """
                UPDATE packages
                SET status = 'ISSUED',
                    shelf_id = NULL,
                    box_id = NULL,
                    last_notified_status = NULL,
                    updated_at = NOW()
                WHERE id = :id
                """
            ),
            {"id": package_id},
        )
        await session.commit()

    logger.info(
        "admin pvz issue pkg=%s weight=%s debit=%s pvz=%s",
        package_id, float(weight), float(debit), pvz_id,
    )
    return {
        "success": True,
        "track_number": pkg[1],
        "weight": float(weight),
        "bonus_debit_kg": float(debit),
        "message": f"Выдан {pkg[1]}",
    }


async def issue_user_ready(
    pvz_id: int,
    user_id: int,
    weight: float,
    bonus_debit_kg: float = 0,
    package_ids: Optional[list] = None,
) -> dict:
    """
    Выдаёт все (или указанные) посылки клиента со статусом READY_FOR_PICKUP.
    Один общий вес на пачку — раскладывается по посылкам так, чтобы сумма совпала.
    Бонус списывается с общего баланса на всю пачку.
    """
    pvz_id, user_id = int(pvz_id), int(user_id)
    try:
        total_weight = Decimal(str(weight or 0))
    except Exception:
        return {"success": False, "message": "Некорректный вес"}
    if total_weight <= 0:
        return {"success": False, "message": "Укажите общий вес больше нуля"}

    requested = Decimal(str(bonus_debit_kg or 0))
    if requested < 0:
        requested = Decimal("0")

    want_ids = None
    if package_ids:
        want_ids = []
        seen = set()
        for raw in package_ids:
            pid = int(raw or 0)
            if pid <= 0 or pid in seen:
                continue
            seen.add(pid)
            want_ids.append(pid)
        if not want_ids:
            return {"success": False, "message": "Нет посылок к выдаче"}

    issued = []
    total_debit = Decimal("0")

    async with async_session() as session:
        try:
            await session.execute(
                sql_text(
                    """
                    ALTER TABLE packages
                    ADD COLUMN IF NOT EXISTS bonus_debited_kg NUMERIC(10, 2) DEFAULT 0
                    """
                )
            )
            bal_row = (
                await session.execute(
                    sql_text("SELECT COALESCE(bonus_balance, 0) FROM users WHERE user_id = :uid"),
                    {"uid": user_id},
                )
            ).first()
            if not bal_row:
                return {"success": False, "message": "Пользователь не найден"}
            balance = Decimal(str(bal_row[0] or 0))

            rows = (
                await session.execute(
                    sql_text(
                        """
                        SELECT
                            pkg.id, pkg.track_number, pkg.status, pkg.weight, pkg.shelf_id,
                            pkg.user_id, pkg.pvz_id, s.pvz_id,
                            COALESCE(pkg.bonus_debited_kg, 0)
                        FROM packages pkg
                        LEFT JOIN shelves s ON s.id = pkg.shelf_id
                        LEFT JOIN users u ON u.user_id = pkg.user_id
                        WHERE pkg.user_id = :uid
                          AND UPPER(TRIM(pkg.status)) = 'READY_FOR_PICKUP'
                          AND (
                            pkg.pvz_id = :pvz
                            OR s.pvz_id = :pvz
                            OR (pkg.pvz_id IS NULL AND u.pvz_id = :pvz)
                          )
                        ORDER BY pkg.id
                        """
                    ),
                    {"uid": user_id, "pvz": pvz_id},
                )
            ).fetchall()
            pkgs = list(rows)
            if want_ids is not None:
                by_id = {int(r[0]): r for r in pkgs}
                missing = [pid for pid in want_ids if pid not in by_id]
                if missing:
                    return {"success": False, "message": "Часть посылок уже не к выдаче"}
                pkgs = [by_id[pid] for pid in want_ids]
            if not pkgs:
                return {"success": False, "message": "Нет посылок к выдаче"}

            n = len(pkgs)
            each = (total_weight / n).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
            shares = [each] * n
            shares[-1] = total_weight - each * (n - 1)
            remaining_debit = min(requested, balance, total_weight)

            for pkg, share in zip(pkgs, shares):
                pid = int(pkg[0])
                await session.execute(
                    sql_text("UPDATE packages SET weight = :w, updated_at = NOW() WHERE id = :id"),
                    {"w": float(share), "id": pid},
                )

                debit = Decimal("0")
                existing_debit = Decimal(str(pkg[8] or 0))
                if remaining_debit > 0 and existing_debit <= 0:
                    from services.bonus_lots import debit as debit_lots

                    want = min(remaining_debit, share)
                    taken = await debit_lots(session, user_id, float(want)) if want > 0 else 0.0
                    debit = Decimal(str(taken))
                    if debit > 0:
                        await session.execute(
                            sql_text("UPDATE packages SET bonus_debited_kg = :d WHERE id = :id"),
                            {"d": float(debit), "id": pid},
                        )
                        remaining_debit -= debit
                        total_debit += debit

                await session.execute(
                    sql_text(
                        """
                        UPDATE packages
                        SET status = 'ISSUED',
                            shelf_id = NULL,
                            box_id = NULL,
                            last_notified_status = NULL,
                            updated_at = NOW()
                        WHERE id = :id
                        """
                    ),
                    {"id": pid},
                )
                issued.append({"package_id": pid, "track_number": pkg[1], "weight": float(share)})

            await session.commit()
        except Exception as e:
            await session.rollback()
            return {"success": False, "message": f"Не удалось выдать: {e}"}

    logger.info(
        "admin pvz bulk issue user=%s pvz=%s n=%s weight=%s debit=%s",
        user_id, pvz_id, len(issued), float(total_weight), float(total_debit),
    )
    n = len(issued)
    return {
        "success": True,
        "issued_count": n,
        "total_weight": float(total_weight),
        "bonus_debit_kg": float(total_debit),
        "packages": issued,
        "message": f"Выдано {n} посылок, {float(total_weight):g} кг",
    }
