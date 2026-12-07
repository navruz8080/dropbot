"""
Сервис для работы админа с посылками
"""
import logging
import re
from datetime import datetime
from typing import Optional, Union
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text as sql_text
from sqlalchemy.exc import IntegrityError
from database.db import async_session

logger = logging.getLogger(__name__)


async def find_open_box_for_pvz(pvz_id: int, session: Optional[AsyncSession] = None) -> Optional[int]:
    """
    Находит открытый бокс для указанного ПВЗ.
    Возвращает ID бокса или None, если открытых боксов нет.
    Порядок как в WorkerBot: сначала самый новый открытый бокс (id DESC).

    Args:
        pvz_id: ID ПВЗ
        session: Опциональная сессия БД. Если не указана, создается новая.
    """
    query = sql_text("""
        SELECT id
        FROM boxes
        WHERE pvz_id = :pvz_id AND UPPER(TRIM(status)) = 'OPEN'
        ORDER BY id DESC
        LIMIT 1
    """)
    if session:
        result = await session.execute(query, {"pvz_id": pvz_id})
        return result.scalar_one_or_none()
    async with async_session() as new_session:
        result = await new_session.execute(query, {"pvz_id": pvz_id})
        return result.scalar_one_or_none()


def _next_box_code_for_prefix(prefix: str, existing_codes: list) -> str:
    """Следующий код PREFIX_NNNN по всем строкам boxes (уникальность box_code глобальная)."""
    pat = re.compile(rf"^{re.escape(prefix)}_(\d+)$")
    max_n = 0
    for code in existing_codes:
        m = pat.match(str(code).strip())
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f"{prefix}_{max_n + 1:04d}"


async def _create_new_box_for_pvz(pvz_id: int, session: AsyncSession) -> int:
    """
    Создаёт новый открытый бокс для ПВЗ (логика как в workerbot services/boxes_service.create_new_box).
    """
    prefix_row = await session.execute(
        sql_text("SELECT code_prefix FROM pvz WHERE id = :pvz_id"),
        {"pvz_id": pvz_id},
    )
    prefix = prefix_row.scalar_one_or_none()
    if not prefix:
        raise ValueError(f"ПВЗ id={pvz_id} не найден")

    codes_res = await session.execute(sql_text("SELECT box_code FROM boxes"))
    all_codes = list(codes_res.scalars().all())
    new_code = _next_box_code_for_prefix(prefix, all_codes)

    ins = await session.execute(
        sql_text("""
            INSERT INTO boxes (pvz_id, box_code, status, created_at, updated_at)
            VALUES (:pvz_id, :box_code, 'OPEN', NOW(), NOW())
            RETURNING id
        """),
        {"pvz_id": pvz_id, "box_code": new_code},
    )
    return ins.scalar_one()


async def find_or_create_open_box_for_pvz(pvz_id: int, session: AsyncSession) -> int:
    """
    Как в WorkerBot (find_or_create_open_box): если нет открытого бокса — создаёт новый.
    Нужно после того, как все боксы по ПВЗ закрыты: иначе посылки оставались без box_id.
    """
    box_id = await find_open_box_for_pvz(pvz_id, session)
    if box_id is not None:
        return box_id
    return await _create_new_box_for_pvz(pvz_id, session)


def parse_cutoff_datetime(value: Union[datetime, str]) -> datetime:
    """ISO-строка или datetime для отсечки (посылки «с этого момента» в БД)."""
    if isinstance(value, datetime):
        return value
    s = str(value).strip().replace("Z", "+00:00")
    return datetime.fromisoformat(s)


async def reconcile_boxes_after_cutoff(cutoff: Union[datetime, str]) -> dict:
    """
    Исправляет ошибочное массовое назначение.

    1) «Новые» боксы: OPEN и boxes.created_at >= cutoff.
       Из них убираются посылки, у которых packages.created_at < cutoff
       (снимается box_id, строки в box_items).

    2) В открытые боксы по ПВЗ попадают только посылки с:
       box_id IS NULL, pvz_id IS NOT NULL, created_at >= cutoff
       (как при обычном добавлении: find_or_create + box_items).

    Посылки без pvz_id не назначаются (skipped_no_pvz — сколько «сирот» без ПВЗ среди
    посылок после cutoff с пустым box_id — для справки).
    """
    ts = parse_cutoff_datetime(cutoff)
    by_pvz: dict[int, int] = {}
    stripped = 0
    updated = 0

    async with async_session() as session:
        # --- 1) Убрать из «новых» боксов посылки, созданные в БД до cutoff ---
        # Новый бокс = OPEN и boxes.created_at >= cutoff (открыт не раньше этой отсечки).
        await session.execute(
            sql_text(
                """
                DELETE FROM box_items bi
                USING packages p, boxes b
                WHERE bi.package_id = p.id
                  AND bi.box_id = b.id
                  AND p.box_id = b.id
                  AND UPPER(TRIM(b.status)) = 'OPEN'
                  AND b.created_at >= :cutoff
                  AND p.created_at < :cutoff
                """
            ),
            {"cutoff": ts},
        )
        strip_res = await session.execute(
            sql_text(
                """
                UPDATE packages p
                SET box_id = NULL, updated_at = NOW()
                FROM boxes b
                WHERE p.box_id = b.id
                  AND UPPER(TRIM(b.status)) = 'OPEN'
                  AND b.created_at >= :cutoff
                  AND p.created_at < :cutoff
                RETURNING p.id
                """
            ),
            {"cutoff": ts},
        )
        stripped = len(strip_res.fetchall())

        # --- 2) Назначить боксы только посылкам с created_at >= cutoff без box_id ---
        res = await session.execute(
            sql_text(
                """
                SELECT id, pvz_id FROM packages
                WHERE box_id IS NULL
                  AND pvz_id IS NOT NULL
                  AND created_at >= :cutoff
                ORDER BY id
                """
            ),
            {"cutoff": ts},
        )
        rows = res.fetchall()

        cnt_no_pvz = await session.execute(
            sql_text(
                """
                SELECT COUNT(*) FROM packages
                WHERE box_id IS NULL AND pvz_id IS NULL AND created_at >= :cutoff
                """
            ),
            {"cutoff": ts},
        )
        skipped_no_pvz = int(cnt_no_pvz.scalar_one() or 0)

        for row in rows:
            pkg_id = int(row[0])
            pvz_id = int(row[1])
            if pvz_id not in by_pvz:
                by_pvz[pvz_id] = await find_or_create_open_box_for_pvz(pvz_id, session)
            box_id = by_pvz[pvz_id]
            await session.execute(
                sql_text(
                    """
                    UPDATE packages
                    SET box_id = :box_id, updated_at = NOW()
                    WHERE id = :pkg_id AND box_id IS NULL
                    """
                ),
                {"box_id": box_id, "pkg_id": pkg_id},
            )
            await session.execute(
                sql_text(
                    """
                    INSERT INTO box_items (box_id, package_id, added_at)
                    VALUES (:box_id, :package_id, NOW())
                    ON CONFLICT (box_id, package_id) DO NOTHING
                    """
                ),
                {"box_id": box_id, "package_id": pkg_id},
            )
            updated += 1

        await session.commit()

    return {
        "success": True,
        "cutoff": ts.isoformat(),
        "stripped_from_new_boxes": stripped,
        "assigned_since_cutoff": updated,
        "skipped_no_pvz_after_cutoff": skipped_no_pvz,
        "by_pvz": by_pvz,
        "message": (
            f"Отсечка: {ts.isoformat()}. "
            f"Убрано из новых боксов (до отсечки): {stripped}. "
            f"Назначено посылок (после отсечки, без бокса): {updated}. "
            f"После отсечки без ПВЗ и без бокса: {skipped_no_pvz}."
        ),
    }


def normalize_track_number(track: str) -> str:
    """Как на складе: без пробелов, верхний регистр."""
    return re.sub(r"\s+", "", (track or "").strip().upper())


async def get_top_users_for_quick_add(
    session: AsyncSession,
    pinned_ids: Optional[list] = None,
    days: int = 30,
    limit: int = 10,
) -> list:
    """
    Кнопки выбора пользователя для быстрого добавления.

    Возвращает объединение:
      1) топ-`limit` пользователей по числу посылок за последние `days` дней;
      2) «закреплённых» в сессии (pinned_ids) — кому уже добавляли в этой пачке.

    Каждый элемент — dict: user_id, full_name, user_code, pvz_id, cnt.
    Сортировка по user_code (пустые в конец), затем по имени — чтобы код с фото
    мгновенно совпадал глазами.
    """
    pinned_ids = [int(x) for x in (pinned_ids or [])]

    top_rows = (
        await session.execute(
            sql_text(
                """
                SELECT u.user_id, u.full_name, u.user_code, u.pvz_id, COUNT(p.id) AS cnt
                FROM packages p
                JOIN users u ON u.user_id = p.user_id
                WHERE p.created_at >= NOW() - (:days * INTERVAL '1 day')
                GROUP BY u.user_id, u.full_name, u.user_code, u.pvz_id
                ORDER BY cnt DESC
                LIMIT :limit
                """
            ),
            {"days": days, "limit": limit},
        )
    ).fetchall()

    result: dict = {}
    for r in top_rows:
        result[int(r[0])] = {
            "user_id": int(r[0]),
            "full_name": r[1],
            "user_code": r[2],
            "pvz_id": r[3],
            "cnt": int(r[4] or 0),
        }

    missing = [uid for uid in pinned_ids if uid not in result]
    if missing:
        pin_rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT u.user_id, u.full_name, u.user_code, u.pvz_id,
                           (SELECT COUNT(*) FROM packages p
                            WHERE p.user_id = u.user_id
                              AND p.created_at >= NOW() - (:days * INTERVAL '1 day')) AS cnt
                    FROM users u
                    WHERE u.user_id = ANY(:ids)
                    """
                ),
                {"days": days, "ids": missing},
            )
        ).fetchall()
        for r in pin_rows:
            result[int(r[0])] = {
                "user_id": int(r[0]),
                "full_name": r[1],
                "user_code": r[2],
                "pvz_id": r[3],
                "cnt": int(r[4] or 0),
            }

    def _sort_key(d: dict):
        code = (d.get("user_code") or "").strip().upper()
        return (code == "", code, (d.get("full_name") or "").lower())

    return sorted(result.values(), key=_sort_key)


async def get_users_received_today(session: AsyncSession, limit: int = 40) -> list:
    """Клиенты, которым сегодня (Душанбе) ставили IU_STOCK — последние сверху."""
    rows = (
        await session.execute(
            sql_text(
                """
                SELECT
                    u.user_id,
                    u.full_name,
                    u.user_code,
                    u.pvz_id,
                    u.phone,
                    COUNT(p.id) AS cnt
                FROM packages p
                JOIN users u ON u.user_id = p.user_id
                WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'IU_STOCK'
                  AND to_char(
                        timezone('Asia/Dushanbe', COALESCE(p.updated_at, p.created_at)::timestamptz),
                        'YYYY-MM-DD'
                      ) = to_char(timezone('Asia/Dushanbe', now()), 'YYYY-MM-DD')
                GROUP BY u.user_id, u.full_name, u.user_code, u.pvz_id, u.phone
                ORDER BY MAX(COALESCE(p.updated_at, p.created_at)) DESC
                LIMIT :limit
                """
            ),
            {"limit": limit},
        )
    ).fetchall()
    return [
        {
            "user_id": int(r[0]),
            "full_name": r[1],
            "user_code": r[2],
            "pvz_id": r[3],
            "phone": r[4],
            "cnt": int(r[5] or 0),
        }
        for r in rows
    ]


async def admin_delete_package(package_id: int) -> dict:
    """
    Полное удаление посылки (для кнопки «Отменить последнее»).

    Удаляет связи box_items и запись о посылке, а также (если таблица есть)
    лог уведомлений — чтобы клиенту не ушло «принято на складе».
    Возвращает {success, track, message}.
    """
    async with async_session() as session:
        try:
            row = (
                await session.execute(
                    sql_text("SELECT track_number FROM packages WHERE id = :pid"),
                    {"pid": package_id},
                )
            ).first()
            if not row:
                return {
                    "success": False,
                    "track": None,
                    "message": "Посылка не найдена (возможно, уже удалена).",
                }
            track = row[0]

            await session.execute(
                sql_text("DELETE FROM box_items WHERE package_id = :pid"),
                {"pid": package_id},
            )

            has_log = (
                await session.execute(
                    sql_text("SELECT to_regclass('public.package_notification_log')")
                )
            ).scalar()
            if has_log:
                await session.execute(
                    sql_text("DELETE FROM package_notification_log WHERE package_id = :pid"),
                    {"pid": package_id},
                )

            await session.execute(
                sql_text("DELETE FROM packages WHERE id = :pid"),
                {"pid": package_id},
            )
            await session.commit()
            return {
                "success": True,
                "track": track,
                "message": f"Посылка {track} удалена.",
            }
        except Exception as e:  # noqa: BLE001
            await session.rollback()
            return {
                "success": False,
                "track": None,
                "message": f"Не удалось удалить посылку: {e}",
            }


async def assign_iu_packages_after_anchor_track(
    anchor_track: Optional[str] = None,
    anchor_package_id: Optional[int] = None,
) -> dict:
    """
    Якорь — посылка, после которой нужно разложить остальное по боксам.

    Задаётся треком ``anchor_track`` или ``anchor_package_id``.

    В открытые боксы по ПВЗ попадают **все** посылки строго **после** якоря
    (по created_at / id), у которых есть ``pvz_id`` и ещё нет ``box_id``.
    Статусы не фильтруются.
    """
    by_pvz: dict[int, int] = {}
    assigned = 0
    if anchor_package_id is None and not anchor_track:
        return {
            "success": False,
            "message": "Нужен трек якоря (anchor_track) или id посылки (anchor_package_id)",
            "assigned": 0,
        }

    async with async_session() as session:
        anchor = None
        norm: Optional[str] = None
        if anchor_package_id is not None:
            ar0 = await session.execute(
                sql_text("SELECT id, created_at FROM packages WHERE id = :pid"),
                {"pid": int(anchor_package_id)},
            )
            anchor = ar0.fetchone()
        if anchor is None and anchor_track:
            norm = normalize_track_number(anchor_track)
            if len(norm) < 3:
                return {
                    "success": False,
                    "message": "Трек слишком короткий",
                    "assigned": 0,
                }
            ar = await session.execute(
                sql_text(
                    """
                    SELECT id, created_at
                    FROM packages
                    WHERE regexp_replace(upper(trim(COALESCE(track_number, ''))),
                          '[[:space:]]', '', 'g') = :norm
                    ORDER BY id ASC
                    LIMIT 1
                    """
                ),
                {"norm": norm},
            )
            anchor = ar.fetchone()
            if not anchor:
                ar2 = await session.execute(
                    sql_text(
                        """
                        SELECT id, created_at
                        FROM packages
                        WHERE regexp_replace(upper(trim(COALESCE(track_number, ''))),
                              '[[:space:]]', '', 'g')
                              LIKE '%' || :norm || '%'
                        ORDER BY id ASC
                        LIMIT 1
                        """
                    ),
                    {"norm": norm},
                )
                anchor = ar2.fetchone()
        if not anchor:
            return {
                "success": False,
                "message": (
                    f"Якорь не найден: трек={anchor_track!r}, package_id={anchor_package_id!r}"
                ),
                "assigned": 0,
            }

        anchor_id = int(anchor[0])
        anchor_ts = anchor[1]

        res = await session.execute(
            sql_text(
                """
                SELECT id, pvz_id FROM packages
                WHERE box_id IS NULL
                  AND pvz_id IS NOT NULL
                  AND (
                    created_at > :anchor_ts
                    OR (created_at = :anchor_ts AND id > :anchor_id)
                  )
                ORDER BY id
                """
            ),
            {"anchor_ts": anchor_ts, "anchor_id": anchor_id},
        )
        rows = res.fetchall()

        for row in rows:
            pkg_id = int(row[0])
            pvz_id = int(row[1])
            if pvz_id not in by_pvz:
                by_pvz[pvz_id] = await find_or_create_open_box_for_pvz(pvz_id, session)
            box_id = by_pvz[pvz_id]
            await session.execute(
                sql_text(
                    """
                    UPDATE packages
                    SET box_id = :box_id, updated_at = NOW()
                    WHERE id = :pkg_id AND box_id IS NULL
                    """
                ),
                {"box_id": box_id, "pkg_id": pkg_id},
            )
            await session.execute(
                sql_text(
                    """
                    INSERT INTO box_items (box_id, package_id, added_at)
                    VALUES (:box_id, :package_id, NOW())
                    ON CONFLICT (box_id, package_id) DO NOTHING
                    """
                ),
                {"box_id": box_id, "package_id": pkg_id},
            )
            assigned += 1

        await session.commit()

    ts_str = anchor_ts.isoformat() if hasattr(anchor_ts, "isoformat") else str(anchor_ts)
    return {
        "success": True,
        "anchor_track": norm,
        "anchor_id": anchor_id,
        "anchor_time": ts_str,
        "assigned": assigned,
        "by_pvz": by_pvz,
        "message": (
            f"Якорь: package id={anchor_id}, время={ts_str}"
            + (f", трек={norm}" if norm else "")
            + f". Назначено посылок (без бокса, после якоря): {assigned}."
        ),
    }


async def clear_all_packages_from_open_boxes() -> dict:
    """
    У всех боксов со статусом OPEN убирает посылки: удаляет строки в box_items,
    обнуляет packages.box_id. Закрытые / в пути / на ПВЗ боксы не затрагиваются.
    """
    async with async_session() as session:
        await session.execute(
            sql_text(
                """
                DELETE FROM box_items bi
                USING boxes b
                WHERE bi.box_id = b.id
                  AND UPPER(TRIM(COALESCE(b.status, ''))) = 'OPEN'
                """
            )
        )
        upd = await session.execute(
            sql_text(
                """
                UPDATE packages p
                SET box_id = NULL, updated_at = NOW()
                FROM boxes b
                WHERE p.box_id = b.id
                  AND UPPER(TRIM(COALESCE(b.status, ''))) = 'OPEN'
                RETURNING p.id
                """
            )
        )
        cleared = len(upd.fetchall())
        await session.commit()

    return {
        "success": True,
        "packages_cleared": cleared,
        "message": f"Снято посылок с открытых боксов: {cleared}. Связи box_items удалены.",
    }


async def admin_add_package_to_user(
    user_id: int,
    track_number: str,
    description: Optional[str] = None
) -> dict:
    """
    Добавляет посылку пользователю от имени админа.
    Автоматически:
    1. Определяет ПВЗ пользователя
    2. Устанавливает статус "IU_STOCK" (Принят на складе ИУ)
    3. Находит открытый бокс для ПВЗ или создаёт новый (как при сканировании в WorkerBot)
    4. Связывает посылку с боксом
    
    Возвращает словарь с результатом:
    {
        "success": bool,
        "package_id": int or None,
        "box_id": int or None,
        "message": str
    }
    """
    from sqlalchemy import text as sql_text

    track_number = (track_number or "").strip()
    if len(track_number) < 3:
        return {
            "success": False,
            "package_id": None,
            "box_id": None,
            "message": "Трек-номер слишком короткий (минимум 3 символа)",
        }

    async with async_session() as session:
        try:
            # 1. ПВЗ пользователя
            pvz_query = sql_text("SELECT pvz_id FROM users WHERE user_id = :user_id")
            pvz_result = await session.execute(pvz_query, {"user_id": user_id})
            pvz_id = pvz_result.scalar_one_or_none()

            if not pvz_id:
                return {
                    "success": False,
                    "package_id": None,
                    "box_id": None,
                    "message": "У пользователя не указан ПВЗ",
                }

            # 2. Мягкая проверка дубликата (гонку закрывает UNIQUE + IntegrityError)
            track_check = sql_text("SELECT id FROM packages WHERE track_number = :track")
            track_result = await session.execute(track_check, {"track": track_number})
            if track_result.scalar_one_or_none():
                return {
                    "success": False,
                    "package_id": None,
                    "box_id": None,
                    "message": f"Посылка с трек-номером {track_number} уже существует",
                }

            box_id = await find_or_create_open_box_for_pvz(pvz_id, session)

            insert_package = sql_text("""
                INSERT INTO packages (
                    user_id,
                    track_number,
                    description,
                    status,
                    pvz_id,
                    box_id,
                    recipient_telegram_id,
                    last_notified_status,
                    created_at,
                    updated_at
                )
                VALUES (
                    :user_id,
                    :track_number,
                    :description,
                    'IU_STOCK',
                    :pvz_id,
                    :box_id,
                    :recipient_telegram_id,
                    'IU_STOCK',
                    NOW(),
                    NOW()
                )
                RETURNING id
            """)

            package_result = await session.execute(
                insert_package,
                {
                    "user_id": user_id,
                    "track_number": track_number,
                    "description": description or "",
                    "pvz_id": pvz_id,
                    "box_id": box_id,
                    "recipient_telegram_id": user_id,
                },
            )
            package_id = package_result.scalar_one()

            if box_id:
                insert_box_item = sql_text("""
                    INSERT INTO box_items (box_id, package_id, added_at)
                    VALUES (:box_id, :package_id, NOW())
                    ON CONFLICT (box_id, package_id) DO NOTHING
                """)
                await session.execute(
                    insert_box_item,
                    {"box_id": box_id, "package_id": package_id},
                )

            await session.commit()

            message = f"Посылка успешно добавлена. ID: {package_id}"
            message += f", назначена в бокс ID: {box_id}"

            return {
                "success": True,
                "package_id": package_id,
                "box_id": box_id,
                "message": message,
            }

        except IntegrityError as e:
            await session.rollback()
            err = str(e.orig) if getattr(e, "orig", None) else str(e)
            if "track_number" in err.lower() or "unique" in err.lower():
                return {
                    "success": False,
                    "package_id": None,
                    "box_id": None,
                    "message": "Этот трек уже существует. Введите другой трек или проверьте дубликат.",
                }
            return {
                "success": False,
                "package_id": None,
                "box_id": None,
                "message": f"Ошибка целостности БД: {err}",
            }
        except Exception as e:
            await session.rollback()
            return {
                "success": False,
                "package_id": None,
                "box_id": None,
                "message": f"Ошибка при добавлении посылки: {str(e)}",
            }


async def promote_awaiting_package_to_iu_stock(
    track_number: str,
    user_id: Optional[int] = None,
    description: Optional[str] = None,
) -> dict:
    """
    Переводит существующую посылку AWAITING_IU → IU_STOCK и кладёт в открытый бокс.
    Если user_id задан и совпадает (или пакет без юзера) — ок.
    Описание клиента не трогаем: категория приёмки («Одежда» и т.п.)
    подставляется только когда название ещё пустое.
    """
    from sqlalchemy import text as sql_text

    track_number = (track_number or "").strip()
    if len(track_number) < 3:
        return {
            "success": False,
            "package_id": None,
            "box_id": None,
            "message": "Трек-номер слишком короткий",
        }

    async with async_session() as session:
        try:
            row = (
                await session.execute(
                    sql_text(
                        """
                        SELECT id, user_id, status, pvz_id, box_id
                        FROM packages
                        WHERE track_number = :t
                        LIMIT 1
                        """
                    ),
                    {"t": track_number},
                )
            ).first()
            if not row:
                return {
                    "success": False,
                    "package_id": None,
                    "box_id": None,
                    "message": "Посылка не найдена",
                }

            package_id = int(row[0])
            pkg_user = int(row[1]) if row[1] else None
            status = (row[2] or "").strip().upper()
            pvz_id = row[3]
            box_id = row[4]

            if status != "AWAITING_IU":
                return {
                    "success": False,
                    "package_id": package_id,
                    "box_id": box_id,
                    "message": f"Статус не AWAITING_IU ({status})",
                }

            if user_id and pkg_user and int(user_id) != pkg_user:
                return {
                    "success": False,
                    "package_id": package_id,
                    "box_id": box_id,
                    "message": "Трек принадлежит другому пользователю",
                }

            target_user = int(user_id) if user_id else pkg_user
            if not target_user:
                return {
                    "success": False,
                    "package_id": package_id,
                    "box_id": box_id,
                    "message": "Не указан пользователь",
                }

            if not pvz_id:
                pvz_id = (
                    await session.execute(
                        sql_text("SELECT pvz_id FROM users WHERE user_id = :uid"),
                        {"uid": target_user},
                    )
                ).scalar_one_or_none()

            if not pvz_id:
                return {
                    "success": False,
                    "package_id": package_id,
                    "box_id": None,
                    "message": "У пользователя не указан ПВЗ",
                }

            if not box_id:
                box_id = await find_or_create_open_box_for_pvz(int(pvz_id), session)

            await session.execute(
                sql_text(
                    """
                    UPDATE packages
                    SET status = 'IU_STOCK',
                        last_notified_status = 'IU_STOCK',
                        user_id = :uid,
                        pvz_id = :pvz_id,
                        box_id = :box_id,
                        recipient_telegram_id = :uid,
                        description = CASE
                            WHEN NULLIF(BTRIM(COALESCE(description, '')), '') IS NOT NULL
                                THEN description
                            ELSE :description
                        END,
                        updated_at = NOW()
                    WHERE id = :pid
                    """
                ),
                {
                    "uid": target_user,
                    "pvz_id": int(pvz_id),
                    "box_id": box_id,
                    "pid": package_id,
                    "description": (description or "").strip() or None,
                },
            )

            if box_id:
                await session.execute(
                    sql_text(
                        """
                        INSERT INTO box_items (box_id, package_id, added_at)
                        VALUES (:box_id, :package_id, NOW())
                        ON CONFLICT (box_id, package_id) DO NOTHING
                        """
                    ),
                    {"box_id": box_id, "package_id": package_id},
                )

            await session.commit()
            return {
                "success": True,
                "package_id": package_id,
                "box_id": box_id,
                "message": f"AWAITING_IU → IU_STOCK, package_id={package_id}",
            }
        except Exception as e:
            await session.rollback()
            return {
                "success": False,
                "package_id": None,
                "box_id": None,
                "message": f"Ошибка promote: {e}",
            }


async def update_package_track_number(package_id: int, new_track: str) -> dict:
    """
    Меняет track_number посылки. Нужно, когда сканер/раскладка записали
    кириллицу вместо YT/SF и т.п. — без pgAdmin.
    """
    package_id = int(package_id)
    new_track = normalize_track_number(new_track)
    if len(new_track) < 3:
        return {"success": False, "message": "Трек слишком короткий (минимум 3 символа)"}

    async with async_session() as session:
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, track_number, user_id, status
                    FROM packages
                    WHERE id = :pid
                    LIMIT 1
                    """
                ),
                {"pid": package_id},
            )
        ).first()
        if not row:
            return {"success": False, "message": "Посылка не найдена"}

        old_track = (row[1] or "").strip()
        if normalize_track_number(old_track) == new_track:
            return {
                "success": True,
                "unchanged": True,
                "package_id": package_id,
                "track_number": new_track,
                "old_track": old_track,
                "user_id": int(row[2]) if row[2] else None,
                "status": row[3],
            }

        clash = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, track_number, user_id, status
                    FROM packages
                    WHERE id <> :pid
                      AND regexp_replace(upper(trim(COALESCE(track_number, ''))), '\\s+', '', 'g') = :norm
                    LIMIT 1
                    """
                ),
                {"pid": package_id, "norm": new_track},
            )
        ).first()
        if clash:
            return {
                "success": False,
                "conflict": True,
                "message": f"Трек уже занят (посылка #{clash[0]}, статус {clash[3] or '—'})",
                "other_package_id": int(clash[0]),
                "other_user_id": int(clash[2]) if clash[2] else None,
            }

        try:
            await session.execute(
                sql_text(
                    """
                    UPDATE packages
                    SET track_number = :t, updated_at = NOW()
                    WHERE id = :pid
                    """
                ),
                {"t": new_track, "pid": package_id},
            )
            await session.commit()
        except IntegrityError:
            await session.rollback()
            return {"success": False, "conflict": True, "message": "Трек уже занят другой посылкой"}
        except Exception as e:
            await session.rollback()
            return {"success": False, "message": f"Не удалось сохранить трек: {e}"}

        return {
            "success": True,
            "unchanged": False,
            "package_id": package_id,
            "track_number": new_track,
            "old_track": old_track,
            "user_id": int(row[2]) if row[2] else None,
            "status": row[3],
        }


ALLOWED_PACKAGE_STATUSES = {
    "AWAITING_IU",
    "IU_STOCK",
    "IN_TRANSIT",
    "AT_PVZ",
    "READY_FOR_PICKUP",
    "ISSUED",
    "CANCELED",
    "PENDING",
    "PROBLEM",
    "IN_STOCK",
}


async def update_package_status(package_id: int, new_status: str) -> dict:
    """
    Ручная смена статуса посылки из Mini App.
    last_notified_status сбрасывается, чтобы клиент получил уведомление.
    Выдача с весом/бонусом — отдельный экран ПВЗ; здесь только статус.
    """
    package_id = int(package_id)
    new_status = (new_status or "").strip().upper()
    if new_status not in ALLOWED_PACKAGE_STATUSES:
        return {"success": False, "message": f"Неизвестный статус: {new_status}"}

    async with async_session() as session:
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT id, track_number, user_id, status
                    FROM packages
                    WHERE id = :pid
                    LIMIT 1
                    """
                ),
                {"pid": package_id},
            )
        ).first()
        if not row:
            return {"success": False, "message": "Посылка не найдена"}

        old_status = (row[3] or "").strip().upper()
        if old_status == new_status:
            return {
                "success": True,
                "unchanged": True,
                "package_id": package_id,
                "track_number": row[1],
                "user_id": int(row[2]) if row[2] else None,
                "status": new_status,
                "old_status": old_status,
            }

        # :st нельзя использовать и как VARCHAR (status), и в IN ('…') — asyncpg
        # падает с AmbiguousParameterError (text vs character varying).
        fill_pvz = new_status in ("AT_PVZ", "READY_FOR_PICKUP")
        try:
            if fill_pvz:
                await session.execute(
                    sql_text(
                        """
                        UPDATE packages
                        SET status = :st,
                            last_notified_status = NULL,
                            updated_at = NOW(),
                            pvz_id = COALESCE(
                                packages.pvz_id,
                                (SELECT u.pvz_id FROM users u WHERE u.user_id = packages.user_id)
                            )
                        WHERE id = :pid
                        """
                    ),
                    {"st": new_status, "pid": package_id},
                )
            else:
                await session.execute(
                    sql_text(
                        """
                        UPDATE packages
                        SET status = :st,
                            last_notified_status = NULL,
                            updated_at = NOW()
                        WHERE id = :pid
                        """
                    ),
                    {"st": new_status, "pid": package_id},
                )
            await session.commit()
        except Exception:
            await session.rollback()
            logger.exception("update_package_status failed for %s -> %s", package_id, new_status)
            return {"success": False, "message": "Не удалось сменить статус"}

        return {
            "success": True,
            "unchanged": False,
            "package_id": package_id,
            "track_number": row[1],
            "user_id": int(row[2]) if row[2] else None,
            "status": new_status,
            "old_status": old_status,
        }

