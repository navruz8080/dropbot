# services/packages_service.py (ИСПРАВЛЕННЫЙ КОД - ORM)

import re
from typing import List, Optional, Dict, Any
from sqlalchemy import select, insert, update
from sqlalchemy.exc import IntegrityError
from datetime import datetime

from database.db import async_session
# 🟢 ИМПОРТИРУЕМ КЛАССЫ ORM (с заглавной буквы)
from database.models import Package, PackageHistory

# Пока трек только у клиента (ещё не принят на складе Иу) — можно править и удалять.
USER_EDITABLE_STATUSES = frozenset({"AWAITING_IU", "PENDING"})

# SQL: свои треки, которые пользователь ещё может менять / удалить.
USER_EDITABLE_STATUS_SQL = """
(
    status IS NULL
    OR btrim(status) = ''
    OR upper(btrim(status)) IN ('AWAITING_IU', 'PENDING')
    OR status ILIKE '%ожид%'
)
"""


def normalize_user_track(track: str) -> str:
    return re.sub(r"\s+", "", (track or "").strip().upper())


def user_can_edit_status(status: Optional[str]) -> bool:
    st = (status or "").strip().upper()
    if not st:
        return True
    if st in USER_EDITABLE_STATUSES:
        return True
    if "ОЖИД" in st:
        return True
    return False 


# ---------------------------------------------------------
# ➕ ДОБАВИТЬ НОВУЮ ПОСЫЛКУ (add_user_package)
# ---------------------------------------------------------
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

async def add_user_package(session: AsyncSession, user_id: int, track: str, description: str, pvz_id: int):
    await session.execute(
        text("""
            INSERT INTO packages(
                user_id,
                track_number,
                description,
                status,
                pvz_id,
                recipient_telegram_id,
                last_notified_status
            )
            VALUES (
                :uid,
                :track,
                :desc,
                'AWAITING_IU',
                :pvz,
                :recipient,
                'AWAITING_IU'
            )
        """),
        {
            "uid": user_id,
            "track": track,
            "desc": description,
            "pvz": pvz_id,
            "recipient": user_id
        }
    )

    await session.commit()



# ---------------------------------------------------------
# 📋 СПИСОК ПОСЫЛОК ПОЛЬЗОВАТЕЛЯ (get_user_packages)
# ---------------------------------------------------------
async def get_user_packages(user_id: int) -> List[Dict[str, Any]]:
    async with async_session() as session:
        # 🟢 Используем класс Package и атрибутивный доступ
        stmt = select(Package).where(Package.user_id == user_id)
        result = await session.execute(stmt)
        # 🟢 Получаем объекты ORM
        rows = result.scalars().all() 

    # Обращение к колонкам через атрибут (r.id)
    return [
        {
            "id": r.id, 
            "track": r.track_number,
            "status": r.status,
            "description": r.description
        }
        for r in rows
    ]


# ---------------------------------------------------------
# 🔍 ПОЛУЧИТЬ ПОСЫЛКУ ПО TRACK NUMBER (get_package_by_track)
# ---------------------------------------------------------
async def get_package_by_track(track: str) -> Optional[Dict[str, Any]]:
    async with async_session() as session:
        # 🟢 Используем класс Package и атрибутивный доступ
        stmt = select(Package).where(Package.track_number == track)
        result = await session.execute(stmt)
        row = result.scalar_one_or_none() # 🟢 Метод для получения одного объекта ORM

    if not row:
        return None

    return {
        "id": row.id,
        "user_id": row.user_id,
        "track": row.track_number,
        "status": row.status,
        "pvz_id": row.pvz_id,
        "description": row.description
    }


# ---------------------------------------------------------
# 🔧 ОБНОВИТЬ СТАТУС ПОСЫЛКИ (update_package_status)
# ---------------------------------------------------------
async def update_package_status(package_id: int, new_status: str):
    async with async_session() as session:
        # 🟢 Используем update() с классом Package
        stmt = (
            update(Package)
            .where(Package.id == package_id)
            .values(status=new_status, updated_at=datetime.utcnow())
        )
        await session.execute(stmt)

        # 🟢 Используем класс PackageHistory
        hist = insert(PackageHistory).values(
            package_id=package_id,
            status=new_status
        )
        await session.execute(hist)

        await session.commit()


# ---------------------------------------------------------
# ❗ ПРОВЕРКА: ТРЕК УЖЕ СУЩЕСТВУЕТ (is_track_exists)
# ---------------------------------------------------------
async def is_track_exists(track: str) -> bool:
    async with async_session() as session:
        # 🟢 Используем класс Package и атрибутивный доступ
        stmt = select(Package.id).where(Package.track_number == track)
        result = await session.execute(stmt)
        return result.scalar() is not None


async def list_user_editable_packages(user_id: int) -> List[Dict[str, Any]]:
    """Треки клиента, которые ещё не приняты на складе — можно менять или удалить."""
    async with async_session() as session:
        rows = (
            await session.execute(
                text(
                    f"""
                    SELECT id, track_number, status
                    FROM packages
                    WHERE user_id = :uid AND {USER_EDITABLE_STATUS_SQL}
                    ORDER BY created_at DESC NULLS LAST, id DESC
                    LIMIT 50
                    """
                ),
                {"uid": user_id},
            )
        ).mappings().all()
    return [
        {"id": int(r["id"]), "track_number": r["track_number"], "status": r["status"]}
        for r in rows
    ]


async def _load_own_package(session, user_id: int, package_id: int):
    row = (
        await session.execute(
            text(
                """
                SELECT id, track_number, status, user_id
                FROM packages
                WHERE id = :pid
                """
            ),
            {"pid": package_id},
        )
    ).mappings().first()
    if not row or int(row["user_id"]) != int(user_id):
        return None, "not_found"
    return row, None


async def _track_taken_by_other(session, package_id: int, track: str) -> bool:
    other = (
        await session.execute(
            text(
                """
                SELECT id FROM packages
                WHERE id <> :pid
                  AND (
                    track_number = :t
                    OR upper(regexp_replace(coalesce(track_number, ''), '\\s+', '', 'g')) = :t
                  )
                LIMIT 1
                """
            ),
            {"pid": package_id, "t": track},
        )
    ).first()
    return other is not None


async def _cleanup_package_refs(session, package_id: int) -> None:
    await session.execute(
        text("DELETE FROM box_items WHERE package_id = :pid"),
        {"pid": package_id},
    )
    await session.execute(
        text("DELETE FROM package_history WHERE package_id = :pid"),
        {"pid": package_id},
    )
    has_log = (
        await session.execute(text("SELECT to_regclass('public.package_notification_log')"))
    ).scalar()
    if has_log:
        await session.execute(
            text("DELETE FROM package_notification_log WHERE package_id = :pid"),
            {"pid": package_id},
        )
    await session.execute(
        text("UPDATE service_requests SET package_id = NULL WHERE package_id = :pid"),
        {"pid": package_id},
    )
    await session.execute(
        text("UPDATE reviews SET package_id = NULL WHERE package_id = :pid"),
        {"pid": package_id},
    )


async def user_update_own_track(user_id: int, package_id: int, new_track: str) -> Dict[str, Any]:
    """Смена трека клиентом. Только свои посылки в AWAITING_IU / PENDING."""
    track = normalize_user_track(new_track)
    if len(track) < 3:
        return {
            "success": False,
            "error": "too_short",
            "message": "Трек слишком короткий. Минимум 3 символа.",
        }

    async with async_session() as session:
        row, err = await _load_own_package(session, user_id, package_id)
        if err:
            return {
                "success": False,
                "error": "not_found",
                "message": "Посылка не найдена.",
            }
        if not user_can_edit_status(row["status"]):
            return {
                "success": False,
                "error": "locked",
                "message": "Этот трек уже принят на складе. Изменить его может только поддержка.",
            }

        current = normalize_user_track(row["track_number"] or "")
        if current == track:
            return {"success": True, "error": None, "track": track, "message": "Трек обновлён."}

        if await _track_taken_by_other(session, package_id, track):
            return {
                "success": False,
                "error": "conflict",
                "message": "Этот трек уже есть в системе. Проверьте номер или напишите в поддержку.",
            }

        try:
            result = await session.execute(
                text(
                    """
                    UPDATE packages
                    SET track_number = :t, updated_at = NOW()
                    WHERE id = :pid AND user_id = :uid
                    RETURNING id
                    """
                ),
                {"t": track, "pid": package_id, "uid": user_id},
            )
            updated = result.fetchone()
            if not updated:
                await session.rollback()
                return {
                    "success": False,
                    "error": "not_found",
                    "message": "Не удалось обновить трек.",
                }
            await session.commit()
        except IntegrityError:
            await session.rollback()
            return {
                "success": False,
                "error": "conflict",
                "message": "Этот трек уже есть в системе. Проверьте номер или напишите в поддержку.",
            }
        except Exception as e:  # noqa: BLE001
            await session.rollback()
            return {
                "success": False,
                "error": "error",
                "message": f"Не удалось обновить трек: {e}",
            }

    return {"success": True, "error": None, "track": track, "message": "Трек обновлён."}


async def user_delete_own_package(user_id: int, package_id: int) -> Dict[str, Any]:
    """Удаление своего трека (номер заказа вместо трека и т.п.). Только до приёмки на складе."""
    async with async_session() as session:
        row, err = await _load_own_package(session, user_id, package_id)
        if err:
            return {
                "success": False,
                "error": "not_found",
                "message": "Посылка не найдена.",
            }
        if not user_can_edit_status(row["status"]):
            return {
                "success": False,
                "error": "locked",
                "message": "Этот трек уже принят на складе. Удалить его может только поддержка.",
            }

        track = row["track_number"]
        try:
            await _cleanup_package_refs(session, package_id)
            deleted = await session.execute(
                text("DELETE FROM packages WHERE id = :pid AND user_id = :uid RETURNING id"),
                {"pid": package_id, "uid": user_id},
            )
            if not deleted.fetchone():
                await session.rollback()
                return {
                    "success": False,
                    "error": "not_found",
                    "message": "Не удалось удалить трек.",
                }
            await session.commit()
        except Exception as e:  # noqa: BLE001
            await session.rollback()
            return {
                "success": False,
                "error": "error",
                "message": f"Не удалось удалить трек: {e}",
            }

    return {
        "success": True,
        "error": None,
        "track": track,
        "message": f"Трек {track} удалён.",
    }