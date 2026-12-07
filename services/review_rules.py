"""Правила отзывов: что публикуем сразу, как показываем автора, как считаем итог. Без базы."""
from __future__ import annotations

import re

# Оценки ниже этой с текстом сначала смотрит администратор.
PUBLISH_FROM = 4
COMMENT_LIMIT = 500
REPLY_LIMIT = 500
# Оценить можно только свежую выдачу, а не все посылки за годы.
RECENT_PICKUP_DAYS = 14
FEED_PAGE = 10
FEED_PAGE_MAX = 30
STARS = (5, 4, 3, 2, 1)


class TextTooLong(ValueError):
    """Текст длиннее лимита. Не режем молча: человек должен сократить сам."""


def short_name(full_name: str | None) -> str:
    """«Ярашева Зарафшон» → «Ярашева З.»: полные ФИО клиентов другим не показываем."""
    parts = str(full_name or "").split()
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[1][0].upper()}."


def pvz_label(name: str | None) -> str:
    """Название ПВЗ без служебных пометок в скобках."""
    return re.sub(r"\s*\([^)]*\)", "", str(name or "")).strip()


def is_low(rating: int) -> bool:
    return int(rating) < PUBLISH_FROM


def publish_now(rating: int, comment: str | None) -> bool:
    """Ждёт проверки только низкая оценка с текстом. Без текста проверять нечего."""
    return not (is_low(rating) and bool((comment or "").strip()))


def review_state(is_published: bool | None, hidden: bool | None) -> str:
    if hidden:
        return "hidden"
    return "published" if is_published else "pending"


def clean_text(text: str | None, limit: int = COMMENT_LIMIT) -> str | None:
    value = str(text or "").strip()
    if not value:
        return None
    if len(value) > limit:
        raise TextTooLong(limit)
    return value


def summarize(counts: dict) -> dict:
    """Итог по оценкам: сколько, средняя и доля каждой звезды."""
    clean = {}
    for stars in STARS:
        try:
            clean[stars] = max(0, int(counts.get(stars) or 0))
        except (TypeError, ValueError):
            clean[stars] = 0
    total = sum(clean.values())
    average = round(sum(stars * n for stars, n in clean.items()) / total, 1) if total else None
    bars = [
        {"stars": stars, "count": clean[stars], "share": round(clean[stars] / total, 3) if total else 0.0}
        for stars in STARS
    ]
    return {"count": total, "average": average, "bars": bars}


def low_review_alert(
    rating: int,
    comment: str | None,
    full_name: str | None,
    user_code: str | None,
    pvz: str | None,
) -> str:
    """Сообщение администраторам о низкой оценке."""
    who = ", ".join(part for part in (str(full_name or "").strip(), str(user_code or "").strip(), pvz_label(pvz)) if part)
    lines = [f"Оценка {int(rating)} из 5"]
    if who:
        lines.append(who)
    text = (comment or "").strip()
    if text:
        lines += ["", f"«{text}»", "", "Текст появится в отзывах только после проверки."]
    else:
        lines += ["", "Без текста."]
    return "\n".join(lines)
