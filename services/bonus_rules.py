"""Правила бонусных кг: курс, срок жизни, когда напомнить и когда сжечь. Без базы."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

# 1 бонусный кг ≈ скидка на доставку.
KG_TO_SOMONI = 30
# Через 3 недели после начисления — напоминание, через 2 месяца — сгорание.
REMIND_AFTER = timedelta(days=21)
EXPIRE_AFTER = timedelta(days=60)


def somoni_of(kg: float | int) -> int:
    return int(round((float(kg) or 0) * KG_TO_SOMONI))


def _aware(moment: datetime | None) -> datetime | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment


def needs_remind(created_at: datetime, reminded_at: datetime | None, now: datetime | None = None) -> bool:
    """Напоминание один раз, когда лоту исполнилось 3 недели."""
    if reminded_at is not None:
        return False
    created = _aware(created_at)
    if created is None:
        return False
    stamp = _aware(now) or datetime.now(timezone.utc)
    return stamp >= created + REMIND_AFTER


def needs_expire(created_at: datetime, remaining_kg: float, now: datetime | None = None) -> bool:
    """Сгорает остаток лота через 2 месяца после начисления."""
    if float(remaining_kg or 0) <= 0:
        return False
    created = _aware(created_at)
    if created is None:
        return False
    stamp = _aware(now) or datetime.now(timezone.utc)
    return stamp >= created + EXPIRE_AFTER


def take_from_lots(lots: list[dict], need: float) -> tuple[list[dict], float]:
    """Списание FIFO: обновлённые лоты и сколько реально сняли."""
    left = round(max(0.0, float(need or 0)), 2)
    if left <= 0:
        return [dict(lot) for lot in lots], 0.0
    taken = 0.0
    next_lots = []
    for lot in lots:
        row = dict(lot)
        remain = round(max(0.0, float(row.get("remaining_kg") or 0)), 2)
        if left <= 0 or remain <= 0:
            next_lots.append(row)
            continue
        use = min(remain, left)
        row["remaining_kg"] = round(remain - use, 2)
        taken = round(taken + use, 2)
        left = round(left - use, 2)
        next_lots.append(row)
    return next_lots, taken
