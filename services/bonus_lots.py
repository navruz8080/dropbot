"""Лоты бонусных кг: начисление, FIFO-списание, напоминание через 3 недели, сгорание через 2 месяца."""
from __future__ import annotations

from sqlalchemy import text

from database.db import async_session
from services.bonus_rules import needs_expire, needs_remind, somoni_of, take_from_lots

_ready = False


async def ensure_bonus_lots(session) -> None:
    """Таблица лотов. Старый баланс без лотов получает один лот «с сегодня»."""
    global _ready
    await session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS bonus_lots (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                amount_kg NUMERIC(10,2) NOT NULL,
                remaining_kg NUMERIC(10,2) NOT NULL,
                source VARCHAR(32) NOT NULL DEFAULT 'referral',
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                reminded_at TIMESTAMPTZ,
                expired_at TIMESTAMPTZ
            )
            """
        )
    )
    await session.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS idx_bonus_lots_user_open
            ON bonus_lots (user_id, created_at)
            WHERE remaining_kg > 0 AND expired_at IS NULL
            """
        )
    )
    # Уже накопленные кг: отсчёт срока с сегодня, как договорились.
    await session.execute(
        text(
            """
            INSERT INTO bonus_lots (user_id, amount_kg, remaining_kg, source, created_at)
            SELECT
                u.user_id,
                ROUND(u.bonus_balance - COALESCE(x.open_kg, 0), 2),
                ROUND(u.bonus_balance - COALESCE(x.open_kg, 0), 2),
                'seed',
                NOW()
            FROM users u
            LEFT JOIN (
                SELECT user_id, SUM(remaining_kg) AS open_kg
                FROM bonus_lots
                WHERE remaining_kg > 0 AND expired_at IS NULL
                GROUP BY user_id
            ) x ON x.user_id = u.user_id
            WHERE COALESCE(u.bonus_balance, 0) > COALESCE(x.open_kg, 0) + 0.0001
            """
        )
    )
    _ready = True


async def credit(session, user_id: int, kg: float, source: str = "referral") -> float:
    """Начислить кг: лот + баланс. Возвращает округлённую сумму."""
    value = round(max(0.0, float(kg or 0)), 2)
    if value <= 0:
        return 0.0
    await ensure_bonus_lots(session)
    await session.execute(
        text(
            """
            INSERT INTO bonus_lots (user_id, amount_kg, remaining_kg, source, created_at)
            VALUES (:uid, :kg, :kg, :source, NOW())
            """
        ),
        {"uid": int(user_id), "kg": value, "source": (source or "referral")[:32]},
    )
    await session.execute(
        text(
            """
            UPDATE users
            SET bonus_balance = COALESCE(bonus_balance, 0) + :kg
            WHERE user_id = :uid
            """
        ),
        {"uid": int(user_id), "kg": value},
    )
    return value


async def debit(session, user_id: int, kg: float) -> float:
    """Списать кг FIFO по лотам и с баланса. Не больше доступного."""
    need = round(max(0.0, float(kg or 0)), 2)
    if need <= 0:
        return 0.0
    await ensure_bonus_lots(session)
    uid = int(user_id)
    bal = float(
        (await session.execute(
            text("SELECT COALESCE(bonus_balance, 0) FROM users WHERE user_id = :uid"),
            {"uid": uid},
        )).scalar()
        or 0
    )
    need = min(need, round(bal, 2))
    if need <= 0:
        return 0.0
    rows = (
        await session.execute(
            text(
                """
                SELECT id, remaining_kg
                FROM bonus_lots
                WHERE user_id = :uid
                  AND remaining_kg > 0
                  AND expired_at IS NULL
                ORDER BY created_at ASC, id ASC
                FOR UPDATE
                """
            ),
            {"uid": uid},
        )
    ).fetchall()
    lots = [{"id": int(r.id), "remaining_kg": float(r.remaining_kg)} for r in rows]
    next_lots, taken = take_from_lots(lots, need)
    for row in next_lots:
        await session.execute(
            text("UPDATE bonus_lots SET remaining_kg = :kg WHERE id = :id"),
            {"kg": float(row["remaining_kg"]), "id": int(row["id"])},
        )
    # Если лотов меньше баланса (старые данные) — всё равно снимем с баланса.
    if taken + 0.0001 < need:
        taken = need
    await session.execute(
        text(
            """
            UPDATE users
            SET bonus_balance = GREATEST(0, COALESCE(bonus_balance, 0) - :kg)
            WHERE user_id = :uid
            """
        ),
        {"uid": uid, "kg": taken},
    )
    return taken


async def add_bonus_kilograms(user_id: int, kg: float, source: str = "referral") -> float:
    async with async_session() as session:
        value = await credit(session, user_id, kg, source)
        await session.commit()
    return value


async def debit_bonus_kilograms_plain(user_id: int, kg: float) -> float:
    async with async_session() as session:
        value = await debit(session, user_id, kg)
        await session.commit()
    return value


async def process_bonus_lifecycle() -> dict:
    """
    Напоминания через 3 недели и сгорание через 2 месяца.
    Возвращает списки событий для уведомлений.
    """
    from services.inbox import deliver_note

    reminded = []
    expired = []
    async with async_session() as session:
        await ensure_bonus_lots(session)
        open_rows = (
            await session.execute(
                text(
                    """
                    SELECT id, user_id, remaining_kg, created_at, reminded_at
                    FROM bonus_lots
                    WHERE remaining_kg > 0 AND expired_at IS NULL
                    ORDER BY created_at ASC, id ASC
                    """
                )
            )
        ).fetchall()

        for row in open_rows:
            lot_id = int(row.id)
            uid = int(row.user_id)
            remain = round(float(row.remaining_kg or 0), 2)
            if needs_expire(row.created_at, remain):
                await session.execute(
                    text(
                        """
                        UPDATE bonus_lots
                        SET remaining_kg = 0, expired_at = NOW()
                        WHERE id = :id
                        """
                    ),
                    {"id": lot_id},
                )
                await session.execute(
                    text(
                        """
                        UPDATE users
                        SET bonus_balance = GREATEST(0, COALESCE(bonus_balance, 0) - :kg)
                        WHERE user_id = :uid
                        """
                    ),
                    {"uid": uid, "kg": remain},
                )
                expired.append({"user_id": uid, "kg": remain, "lot_id": lot_id})
                continue
            if needs_remind(row.created_at, row.reminded_at):
                await session.execute(
                    text("UPDATE bonus_lots SET reminded_at = NOW() WHERE id = :id"),
                    {"id": lot_id},
                )
                reminded.append({"user_id": uid, "kg": remain, "lot_id": lot_id})

        await session.commit()

    # Группируем по пользователю: одно уведомление на сумму.
    def _merge(events: list[dict]) -> dict[int, float]:
        total = {}
        for item in events:
            uid = int(item["user_id"])
            total[uid] = round(total.get(uid, 0.0) + float(item["kg"]), 2)
        return total

    for uid, kg in _merge(reminded).items():
        try:
            await deliver_note(
                uid,
                "bonus_remind",
                {"kg": f"{kg:.2f}", "somoni": somoni_of(kg)},
            )
        except Exception as error:
            print(f"❌ Напоминание о бонусах {uid}: {type(error).__name__}")

    for uid, kg in _merge(expired).items():
        try:
            await deliver_note(
                uid,
                "bonus_expired",
                {"kg": f"{kg:.2f}", "somoni": somoni_of(kg)},
            )
        except Exception as error:
            print(f"❌ Сгорание бонусов {uid}: {type(error).__name__}")

    return {
        "reminded": len(reminded),
        "expired": len(expired),
        "remind_users": len(_merge(reminded)),
        "expire_users": len(_merge(expired)),
    }
