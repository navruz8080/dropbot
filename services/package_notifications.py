import asyncio
from typing import TYPE_CHECKING
from collections import defaultdict

from sqlalchemy import text

from database.db import async_session
from services.users import get_user_language
from services.inbox import (
    count_unread,
    ensure_inbox,
    insert_note,
    market_near_candidates,
    ping_bot,
)
from services.inbox_text import STATUS_KIND, should_ping

if TYPE_CHECKING:
    from aiogram import Bot


async def ensure_package_schema_columns() -> None:
    """Вызывать при старте бота: колонки для посылок и логов уведомлений."""
    await _ensure_notification_tables_and_columns()


async def _ensure_notification_tables_and_columns() -> None:
    """
    Безопасно добавляет недостающие колонки/таблицы для уведомлений.
    """
    async with async_session() as session:
        await session.execute(
            text(
                """
                ALTER TABLE packages
                ADD COLUMN IF NOT EXISTS recipient_telegram_id BIGINT
                """
            )
        )
        # Нужно для admin_add_package_to_user (назначение в открытый бокс ПВЗ)
        await session.execute(
            text(
                """
                ALTER TABLE packages
                ADD COLUMN IF NOT EXISTS box_id INTEGER REFERENCES boxes(id)
                """
            )
        )
        await session.execute(
            text(
                """
                ALTER TABLE packages
                ADD COLUMN IF NOT EXISTS last_notified_status VARCHAR(100)
                """
            )
        )
        await session.execute(
            text(
                """
                ALTER TABLE packages
                ADD COLUMN IF NOT EXISTS custom_label VARCHAR(120)
                """
            )
        )
        await session.execute(
            text(
                """
                ALTER TABLE packages
                ADD COLUMN IF NOT EXISTS referral_bonus_processed BOOLEAN DEFAULT FALSE
                """
            )
        )
        await session.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS package_notification_log (
                    id SERIAL PRIMARY KEY,
                    package_id INTEGER NOT NULL,
                    event_type VARCHAR(100) NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW(),
                    UNIQUE(package_id, event_type)
                )
                """
            )
        )
        # Таблица могла быть создана раньше без UNIQUE. ON CONFLICT без индекса
        # не фиксирует отправку, и напоминание уходит снова на следующем 5-минутном цикле.
        await session.execute(
            text(
                """
                DELETE FROM package_notification_log a
                USING package_notification_log b
                WHERE a.id > b.id
                  AND a.package_id = b.package_id
                  AND a.event_type = b.event_type
                """
            )
        )
        await session.execute(
            text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS ux_package_notification_log_package_event
                ON package_notification_log (package_id, event_type)
                """
            )
        )
        await session.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS notification_meta (
                    meta_key VARCHAR(100) PRIMARY KEY,
                    meta_value VARCHAR(200),
                    updated_at TIMESTAMP DEFAULT NOW()
                )
                """
            )
        )
        await ensure_inbox(session)
        await session.commit()


def _safe_int(value):
    try:
        if value is None:
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _track_payload(rows, pvz_name: str = "") -> dict:
    tracks = []
    for row in rows:
        item = {"id": int(row.id), "track": str(row.track_number or "")}
        name = str(getattr(row, "custom_label", "") or "").strip() or str(
            getattr(row, "description", "") or ""
        ).strip()
        if name:
            item["name"] = name
            item["label"] = name
        status = str(getattr(row, "status", "") or "").strip().upper()
        if status:
            item["status"] = status
        weight = _safe_float(getattr(row, "weight", None))
        if weight > 0:
            item["weight"] = round(weight, 2)
        place = str(getattr(row, "pvz_name", "") or "").strip()
        if place:
            item["pvz"] = place
        tracks.append(item)
    payload = {"count": len(tracks), "tracks": tracks}
    name = (pvz_name or "").strip()
    if name:
        payload["pvz"] = name
    weight = round(sum(_safe_float(row.weight) for row in rows), 2)
    if weight > 0:
        payload["weight"] = f"{weight:.2f}"
    return payload


def _safe_float(value) -> float:
    try:
        if value is None:
            return 0.0
        return float(value)
    except (TypeError, ValueError):
        return 0.0


async def process_package_notifications(
    bot: "Bot",
    pickup_reminder_days: int = 3,
    second_pickup_reminder_days: int = 5,
) -> None:
    """
    1) Шлёт уведомление при изменении статуса посылки (если статус != last_notified_status).
    2) Шлёт первое разовое напоминание для READY_FOR_PICKUP спустя N дней.
    3) Шлёт второе разовое напоминание спустя M дней.
    """
    await _ensure_notification_tables_and_columns()

    async with async_session() as session:
        # Тихий старт: не тревожим старые посылки после обновления логики.
        # Один раз синхронизируем текущие статусы как уже уведомленные.
        bootstrap_done = (
            await session.execute(
                text(
                    """
                    SELECT meta_value
                    FROM notification_meta
                    WHERE meta_key = 'status_grouping_bootstrap_done'
                    """
                )
            )
        ).scalar_one_or_none()
        if bootstrap_done != "1":
            await session.execute(
                text(
                    """
                    UPDATE packages
                    SET last_notified_status = status
                    WHERE status IS NOT NULL
                    """
                )
            )
            await session.execute(
                text(
                    """
                    INSERT INTO notification_meta (meta_key, meta_value, updated_at)
                    VALUES ('status_grouping_bootstrap_done', '1', NOW())
                    ON CONFLICT (meta_key)
                    DO UPDATE SET meta_value = EXCLUDED.meta_value, updated_at = NOW()
                    """
                )
            )
            await session.commit()
            return

        status_rows = (
            await session.execute(
                text(
                    """
                    SELECT
                        p.id,
                        p.user_id,
                        COALESCE(p.recipient_telegram_id, p.user_id) AS chat_id,
                        p.track_number,
                        p.description,
                        p.custom_label,
                        p.weight,
                        p.status,
                        pvz.name AS pvz_name
                    FROM packages p
                    LEFT JOIN pvz ON pvz.id = p.pvz_id
                    WHERE p.status IS NOT NULL
                      AND (p.last_notified_status IS NULL OR p.last_notified_status <> p.status)
                    ORDER BY p.updated_at DESC NULLS LAST, p.created_at DESC
                    LIMIT 200
                    """
                )
            )
        ).fetchall()

        from services.parcel_widget import UNREACHABLE, send_status_notice
        from services.review_widget import send_review_notice, wants_review_card

        # Карточки статуса копим и шлём после commit: сеть не держит открытую транзакцию.
        cards: list[tuple] = []
        # После выдачи: карточка «оцените выдачу» → форма в Mini App.
        review_cards: list[tuple] = []
        themed_statuses = {"IU_STOCK", "IN_TRANSIT", "AT_PVZ", "READY_FOR_PICKUP"}
        widget_users: set[int] = set()
        unreachable: set[int] = set()
        other_ping: set[int] = set()
        package_kinds = {"iu_stock", "transit", "at_pvz", "ready", "reminder"}

        grouped_status_rows = defaultdict(list)
        for row in status_rows:
            user_id = _safe_int(row.user_id)
            chat_id = _safe_int(row.chat_id) or user_id
            status = str(row.status or "").strip().upper()
            if not chat_id or not user_id or not status:
                continue
            grouped_status_rows[(chat_id, user_id, status)].append(row)

        # unread на старте цикла: пока человек не прочитал, второй пинг не шлём.
        original_unread: dict[int, int] = {}
        added: dict[int, int] = {}
        ready_n: dict[int, int] = {}
        chats: dict[int, int] = {}

        async def add_note(user_id: int, chat_id: int, kind: str, payload: dict, ready_add: int = 0) -> None:
            if user_id not in original_unread:
                original_unread[user_id] = await count_unread(session, user_id)
                added[user_id] = 0
                ready_n[user_id] = 0
                chats[user_id] = chat_id
            await insert_note(session, user_id, kind, payload)
            if kind not in package_kinds:
                other_ping.add(user_id)
            added[user_id] += 1
            ready_n[user_id] += ready_add
            chats[user_id] = chat_id

        async def mark_status(package_id: int, status: str) -> None:
            await session.execute(
                text(
                    """
                    UPDATE packages
                    SET last_notified_status = :st
                    WHERE id = :pid
                    """
                ),
                {"st": status, "pid": package_id},
            )

        for (chat_id, user_id, status), rows in grouped_status_rows.items():
            kind = STATUS_KIND.get(status)
            for row in rows:
                package_id = _safe_int(row.id)
                if package_id:
                    await mark_status(package_id, status)
            pvz_name = ""
            for row in rows:
                name = str(getattr(row, "pvz_name", "") or "").strip()
                if name:
                    pvz_name = name
                    break
            if status in themed_statuses:
                cards.append((chat_id, user_id, rows, status, pvz_name))
            elif status == "ISSUED" and wants_review_card(chat_id):
                review_cards.append((chat_id, len(rows)))
            if not kind:
                continue
            payload = _track_payload(rows, pvz_name)
            ready_add = payload["count"] if kind == "ready" else 0
            await add_note(user_id, chat_id, kind, payload, ready_add)

        reminder_rows = (
            await session.execute(
                text(
                    """
                    SELECT
                        p.id,
                        p.user_id,
                        COALESCE(p.recipient_telegram_id, p.user_id) AS chat_id,
                        p.track_number,
                        p.description,
                        p.custom_label,
                        p.weight,
                        'READY_FOR_PICKUP' AS status,
                        pvz.name AS pvz_name,
                        COALESCE(p.updated_at, p.created_at) AS status_dt
                    FROM packages p
                    LEFT JOIN pvz ON pvz.id = p.pvz_id
                    WHERE UPPER(TRIM(p.status)) = 'READY_FOR_PICKUP'
                      AND COALESCE(p.updated_at, p.created_at) <= NOW() - (:days * INTERVAL '1 day')
                      AND NOT EXISTS (
                          SELECT 1 FROM package_notification_log l
                          WHERE l.package_id = p.id
                            AND l.event_type = 'READY_FOR_PICKUP_REMINDER_1'
                      )
                    ORDER BY p.updated_at ASC NULLS LAST
                    LIMIT 200
                    """
                ),
                {"days": pickup_reminder_days},
            )
        ).fetchall()

        grouped_reminder_rows = defaultdict(list)
        for row in reminder_rows:
            user_id = _safe_int(row.user_id)
            chat_id = _safe_int(row.chat_id) or user_id
            if not chat_id or not user_id:
                continue
            grouped_reminder_rows[(chat_id, user_id)].append(row)

        for (chat_id, user_id), rows in grouped_reminder_rows.items():
            await add_note(user_id, chat_id, "reminder", _track_payload(rows))
            cards.append((chat_id, user_id, rows, None, None))
            for row in rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO package_notification_log (package_id, event_type, created_at)
                        VALUES (:pid, 'READY_FOR_PICKUP_REMINDER_1', NOW())
                        ON CONFLICT (package_id, event_type) DO NOTHING
                        """
                    ),
                    {"pid": row.id},
                )

        # Начисление бонуса инвайтеру после выдачи (ISSUED): 5% от веса.
        # Несколько посылок одного друга за цикл — одно уведомление с суммой.
        bonus_rows = (
            await session.execute(
                text(
                    """
                    SELECT
                        p.id AS package_id,
                        p.user_id AS invited_id,
                        p.weight AS package_weight,
                        u.referral_id AS referrer_id
                    FROM packages p
                    JOIN users u ON u.user_id = p.user_id
                    WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                      AND COALESCE(p.referral_bonus_processed, FALSE) = FALSE
                      AND u.referral_id IS NOT NULL
                    ORDER BY p.updated_at ASC NULLS LAST, p.created_at ASC
                    LIMIT 200
                    """
                )
            )
        ).fetchall()

        bonus_groups = defaultdict(list)
        for row in bonus_rows:
            package_id = _safe_int(row.package_id)
            invited_id = _safe_int(row.invited_id)
            referrer_id = _safe_int(row.referrer_id)
            if not package_id or not invited_id or not referrer_id:
                continue
            bonus_groups[(referrer_id, invited_id)].append(row)

        for (referrer_id, invited_id), group_rows in bonus_groups.items():
            total_weight = 0.0
            total_bonus = 0.0
            credited = 0
            for row in group_rows:
                package_id = _safe_int(row.package_id)
                weight = _safe_float(row.package_weight)
                bonus_value = round(weight * 0.05, 2)
                if not package_id:
                    continue
                if bonus_value <= 0:
                    await session.execute(
                        text(
                            """
                            UPDATE packages
                            SET referral_bonus_processed = TRUE
                            WHERE id = :pid
                            """
                        ),
                        {"pid": package_id},
                    )
                    continue

                from services.bonus_lots import credit

                await credit(session, referrer_id, bonus_value, source="referral")
                await session.execute(
                    text(
                        """
                        INSERT INTO referrals (referrer_id, invited_id, order_id, bonus_given, created_at)
                        VALUES (:referrer_id, :invited_id, NULL, :bonus_given, NOW())
                        """
                    ),
                    {
                        "referrer_id": referrer_id,
                        "invited_id": invited_id,
                        "bonus_given": bonus_value,
                    },
                )
                await session.execute(
                    text(
                        """
                        UPDATE packages
                        SET referral_bonus_processed = TRUE
                        WHERE id = :pid
                        """
                    ),
                    {"pid": package_id},
                )
                total_weight += weight
                total_bonus += bonus_value
                credited += 1

            if credited <= 0:
                continue

            total_weight = round(total_weight, 2)
            total_bonus = round(total_bonus, 2)
            from services.bonus_rules import somoni_of

            somoni = somoni_of(total_bonus)
            await add_note(
                referrer_id,
                referrer_id,
                "bonus",
                {
                    "kg": f"{total_bonus:.2f}",
                    "somoni": somoni,
                    "weight": f"{total_weight:.2f}",
                    "count": credited,
                },
            )

        try:
            near_rows = await market_near_candidates(session)
        except Exception as near_error:
            near_rows = []
            print(f"❌ Подборка маркета для уведомлений: {near_error}")
        for near in near_rows:
            await add_note(
                int(near["user_id"]),
                int(near["user_id"]),
                "market_near",
                {"count": int(near["count"]), "city": near["city"]},
            )

        await session.commit()

        for chat_id, user_id, rows, status, pvz_name in cards:
            try:
                delivered, how = await send_status_notice(chat_id, rows, status=status, pvz=pvz_name)
            except Exception as card_error:
                delivered, how = False, type(card_error).__name__
            if delivered:
                widget_users.add(user_id)
            elif how == UNREACHABLE:
                unreachable.add(user_id)
            else:
                print(f"❌ Статус для {user_id} не доставлен ({how}), остаётся общий пинг")

        for chat_id, count in review_cards:
            try:
                delivered, how = await send_review_notice(chat_id, count)
            except Exception as review_error:
                delivered, how = False, type(review_error).__name__
            if not delivered and how != UNREACHABLE:
                print(f"❌ Карточка отзыва для {chat_id} не доставлена ({how})")

        for user_id, unread_before in original_unread.items():
            ready = ready_n.get(user_id, 0)
            # Карточка уже сказала всё о посылках; второй пинг нужен только для прочего.
            if user_id in widget_users and user_id not in other_ping:
                continue
            # Клиент остановил бота: пинг тоже не дойдёт.
            if user_id in unreachable and user_id not in widget_users and user_id not in other_ping:
                continue
            if not should_ping(unread_before, ready > 0):
                continue
            try:
                lang = await get_user_language(user_id)
                await ping_bot(
                    bot,
                    chats.get(user_id) or user_id,
                    lang,
                    unread_before + added.get(user_id, 0),
                    ready,
                )
            except Exception as ping_error:
                print(f"❌ Пинг уведомлений для {user_id}: {ping_error}")


async def start_package_notifications_loop(
    bot: "Bot",
    interval_minutes: int = 5,
    pickup_reminder_days: int = 3,
    second_pickup_reminder_days: int = 5,
) -> None:
    """
    Фоновый цикл проверки уведомлений по посылкам.
    """
    interval_seconds = max(30, interval_minutes * 60)
    print(f"📮 Цикл уведомлений по посылкам запущен. Интервал: {interval_minutes} мин.")
    while True:
        try:
            await run_package_notifications(
                bot,
                pickup_reminder_days=pickup_reminder_days,
                second_pickup_reminder_days=second_pickup_reminder_days,
            )
        except Exception as e:
            print(f"❌ Ошибка в цикле уведомлений по посылкам: {e}")
        await asyncio.sleep(interval_seconds)



_notify_lock = asyncio.Lock()


async def run_package_notifications(bot: "Bot", **kwargs) -> None:
    """Один проход за раз: слушатель статуса и пятиминутный запасной цикл."""
    async with _notify_lock:
        await process_package_notifications(bot, **kwargs)


async def listen_package_status(
    bot: "Bot",
    pickup_reminder_days: int = 3,
    second_pickup_reminder_days: int = 5,
) -> None:
    """Сразу после смены статуса в базе, не дожидаясь пяти минут."""
    import asyncpg

    from database.db import DB_HOST, DB_NAME, DB_PASS, DB_PORT, DB_USER

    print("Слушаю смену статуса посылок.", flush=True)
    while True:
        conn = None
        try:
            conn = await asyncpg.connect(
                user=DB_USER,
                password=DB_PASS,
                host=DB_HOST,
                port=int(DB_PORT),
                database=DB_NAME,
            )
            await conn.execute("SET application_name = 'dropbot-status-listen'")
            queue: asyncio.Queue = asyncio.Queue()

            def _on_notify(connection, pid, channel, payload):
                queue.put_nowait(payload)

            await conn.add_listener("package_status", _on_notify)
            while True:
                await queue.get()
                await asyncio.sleep(0.5)
                while True:
                    try:
                        queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                try:
                    await run_package_notifications(
                        bot,
                        pickup_reminder_days=pickup_reminder_days,
                        second_pickup_reminder_days=second_pickup_reminder_days,
                    )
                except Exception as exc:
                    print(f"Уведомление по статусу: {exc}", flush=True)
        except Exception as exc:
            print(f"Слушатель статусов: {exc}", flush=True)
            await asyncio.sleep(3)
        finally:
            if conn is not None:
                try:
                    await conn.close()
                except Exception:
                    pass

