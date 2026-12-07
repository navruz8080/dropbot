"""Отзывы в базе: лента, одна оценка за выдачу, проверка и ответы Drop."""
from __future__ import annotations

from sqlalchemy import text

from database.db import async_session
from services.review_rules import (
    FEED_PAGE,
    FEED_PAGE_MAX,
    RECENT_PICKUP_DAYS,
    is_low,
    publish_now,
    pvz_label,
    review_state,
    short_name,
    summarize,
)

NOTHING_TO_RATE = "nothing"
ALREADY_RATED = "done"
ADMIN_FILTERS = {
    "wait": "r.is_published = FALSE AND COALESCE(r.hidden, FALSE) = FALSE",
    "low": "r.rating < 4",
    "all": "TRUE",
}

_columns_ready = False

# Когда посылку выдали: запись в истории, а если её нет — последнее изменение.
_ISSUED_AT = """
    COALESCE(
        (SELECT MAX(h.timestamp) FROM package_history h
         WHERE h.package_id = p.id AND h.status = 'ISSUED'),
        p.updated_at
    )
"""

_FEED_WHERE = """
    r.is_published = TRUE
    AND COALESCE(r.hidden, FALSE) = FALSE
    AND COALESCE(TRIM(r.comment), '') <> ''
"""


class ReviewError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


async def ensure_review_columns(session) -> None:
    """Поля для скрытия и ответа. Добавляем один раз на процесс."""
    global _columns_ready
    if _columns_ready:
        return
    for column in (
        "hidden BOOLEAN NOT NULL DEFAULT FALSE",
        "reply_text TEXT",
        "replied_at TIMESTAMP",
        "reply_by BIGINT",
    ):
        await session.execute(text(f"ALTER TABLE reviews ADD COLUMN IF NOT EXISTS {column}"))
    await session.commit()
    _columns_ready = True


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def _reply(row) -> dict | None:
    body = str(getattr(row, "reply_text", "") or "").strip()
    if not body:
        return None
    return {"text": body, "at": _iso(getattr(row, "replied_at", None))}


def _public_item(row, viewer_id: int) -> dict:
    return {
        "id": int(row.id),
        "name": short_name(row.full_name),
        "pvz": pvz_label(row.pvz),
        "rating": int(row.rating or 0),
        "comment": str(row.comment or "").strip(),
        "created_at": _iso(row.created_at),
        "days_ago": int(row.days_ago or 0),
        "reply": _reply(row),
        "mine": int(row.user_id or 0) == int(viewer_id),
        "face_id": int(getattr(row, "face_id", 0) or 0),
        "avatar": getattr(row, "avatar", None),
    }


async def _pickup(session, user_id: int):
    """Последняя свежая выдача, которую человек ещё не оценил. Одна на выдачу, не на посылку."""
    return (
        await session.execute(
            text(
                f"""
                SELECT p.id, p.track_number, p.description, p.custom_label, {_ISSUED_AT} AS issued_at
                FROM packages p
                WHERE p.user_id = :uid
                  AND UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                  AND {_ISSUED_AT} >= NOW() - (:days * INTERVAL '1 day')
                  AND {_ISSUED_AT} > COALESCE(
                        (SELECT MAX(r.created_at) FROM reviews r WHERE r.user_id = :uid),
                        TIMESTAMP 'epoch'
                      )
                  AND NOT EXISTS (
                        SELECT 1 FROM reviews r
                        WHERE r.package_id = p.id AND r.user_id = :uid
                      )
                ORDER BY issued_at DESC, p.id DESC
                LIMIT 1
                """
            ),
            {"uid": int(user_id), "days": RECENT_PICKUP_DAYS},
        )
    ).first()


async def reviewable(user_id: int) -> list[dict]:
    """Пусто или одна запись: свежая выдача без оценки."""
    async with async_session() as session:
        await ensure_review_columns(session)
        row = await _pickup(session, user_id)
    if not row:
        return []
    return [{
        "id": int(row.id),
        "track_number": str(row.track_number or ""),
        "description": row.description,
        "custom_label": row.custom_label,
        "issued_at": row.issued_at,
    }]


async def feed(user_id: int, offset: int = 0, limit: int = FEED_PAGE) -> dict:
    """Итог по всем оценкам, страница отзывов с текстом и последний отзыв самого человека."""
    start = max(0, int(offset or 0))
    size = min(max(1, int(limit or FEED_PAGE)), FEED_PAGE_MAX)
    uid = int(user_id)
    async with async_session() as session:
        await ensure_review_columns(session)
        from services.face_id import ensure_face_column

        await ensure_face_column(session)
        counts = (
            await session.execute(
                text(
                    """
                    SELECT rating, COUNT(*) AS n FROM reviews
                    WHERE COALESCE(hidden, FALSE) = FALSE
                    GROUP BY rating
                    """
                )
            )
        ).fetchall()
        total = int(
            (await session.execute(text(f"SELECT COUNT(*) FROM reviews r WHERE {_FEED_WHERE}"))).scalar() or 0
        )
        rows = (
            await session.execute(
                text(
                    f"""
                    SELECT r.id, r.user_id, r.rating, r.comment, r.created_at,
                           (CURRENT_DATE - r.created_at::date) AS days_ago,
                           r.reply_text, r.replied_at, u.full_name, u.avatar,
                           COALESCE(u.face_id, MOD(ABS(u.user_id), 48)) AS face_id,
                           pv.name AS pvz
                    FROM reviews r
                    LEFT JOIN users u ON u.user_id = r.user_id
                    LEFT JOIN pvz pv ON pv.id = u.pvz_id
                    WHERE {_FEED_WHERE}
                    ORDER BY r.created_at DESC, r.id DESC
                    LIMIT :lim OFFSET :off
                    """
                ),
                {"lim": size, "off": start},
            )
        ).fetchall()
        own = (
            await session.execute(
                text(
                    """
                    SELECT r.id, r.user_id, r.rating, r.comment, r.created_at,
                           (CURRENT_DATE - r.created_at::date) AS days_ago,
                           r.reply_text, r.replied_at, r.is_published,
                           COALESCE(r.hidden, FALSE) AS hidden,
                           u.full_name, u.avatar,
                           COALESCE(u.face_id, MOD(ABS(u.user_id), 48)) AS face_id,
                           pv.name AS pvz
                    FROM reviews r
                    LEFT JOIN users u ON u.user_id = r.user_id
                    LEFT JOIN pvz pv ON pv.id = u.pvz_id
                    WHERE r.user_id = :uid
                    ORDER BY r.created_at DESC, r.id DESC
                    LIMIT 1
                    """
                ),
                {"uid": uid},
            )
        ).first()
    mine = None
    if own:
        mine = {**_public_item(own, uid), "state": review_state(own.is_published, own.hidden)}
    return {
        "summary": summarize({row.rating: row.n for row in counts}),
        "items": [_public_item(row, uid) for row in rows],
        "total": total,
        "has_more": start + len(rows) < total,
        "mine": mine,
    }


async def submit(user_id: int, rating: int, comment: str | None) -> dict:
    """Одна оценка за выдачу. Возвращает id, опубликован ли текст сразу и данные для оповещения."""
    uid = int(user_id)
    published = publish_now(rating, comment)
    async with async_session() as session:
        await ensure_review_columns(session)
        # Двойное нажатие «Отправить» не должно дать два отзыва.
        await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": uid})
        pickup = await _pickup(session, uid)
        if not pickup:
            recent = (
                await session.execute(
                    text(
                        f"""
                        SELECT 1 FROM packages p
                        WHERE p.user_id = :uid
                          AND UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                          AND {_ISSUED_AT} >= NOW() - (:days * INTERVAL '1 day')
                        LIMIT 1
                        """
                    ),
                    {"uid": uid, "days": RECENT_PICKUP_DAYS},
                )
            ).first()
            await session.rollback()
            raise ReviewError(ALREADY_RATED if recent else NOTHING_TO_RATE)
        review_id = (
            await session.execute(
                text(
                    """
                    INSERT INTO reviews (user_id, package_id, rating, comment, is_published, created_at)
                    VALUES (:uid, :pid, :rating, :comment, :published, NOW())
                    RETURNING id
                    """
                ),
                {
                    "uid": uid,
                    "pid": int(pickup.id),
                    "rating": int(rating),
                    "comment": comment,
                    "published": published,
                },
            )
        ).scalar_one()
        author = (
            await session.execute(
                text(
                    """
                    SELECT u.full_name, u.user_code, pv.name AS pvz
                    FROM users u LEFT JOIN pvz pv ON pv.id = u.pvz_id
                    WHERE u.user_id = :uid
                    """
                ),
                {"uid": uid},
            )
        ).first()
        await session.commit()
    return {
        "id": int(review_id),
        "published": published,
        "low": is_low(rating),
        "full_name": getattr(author, "full_name", "") or "",
        "user_code": getattr(author, "user_code", "") or "",
        "pvz": getattr(author, "pvz", "") or "",
    }


def _admin_item(row) -> dict:
    return {
        "id": int(row.id),
        "user_id": int(row.user_id or 0),
        "full_name": str(row.full_name or "").strip(),
        "user_code": str(row.user_code or "").strip(),
        "username": str(row.username or "").strip(),
        "pvz": pvz_label(row.pvz),
        "rating": int(row.rating or 0),
        "comment": str(row.comment or "").strip(),
        "created_at": _iso(row.created_at),
        "days_ago": int(row.days_ago or 0),
        "state": review_state(row.is_published, row.hidden),
        "reply": _reply(row),
        "face_id": int(getattr(row, "face_id", 0) or 0),
        "avatar": getattr(row, "avatar", None),
    }


async def admin_list(kind: str = "wait", offset: int = 0, limit: int = FEED_PAGE_MAX) -> dict:
    where = ADMIN_FILTERS.get(kind) or ADMIN_FILTERS["wait"]
    start = max(0, int(offset or 0))
    size = min(max(1, int(limit or FEED_PAGE_MAX)), 100)
    async with async_session() as session:
        await ensure_review_columns(session)
        from services.face_id import ensure_face_column

        await ensure_face_column(session)
        total = int((await session.execute(text(f"SELECT COUNT(*) FROM reviews r WHERE {where}"))).scalar() or 0)
        rows = (
            await session.execute(
                text(
                    f"""
                    SELECT r.id, r.user_id, r.rating, r.comment, r.created_at,
                           (CURRENT_DATE - r.created_at::date) AS days_ago,
                           r.is_published, COALESCE(r.hidden, FALSE) AS hidden,
                           r.reply_text, r.replied_at,
                           u.full_name, u.user_code, u.username, u.avatar,
                           COALESCE(u.face_id, MOD(ABS(u.user_id), 48)) AS face_id,
                           pv.name AS pvz
                    FROM reviews r
                    LEFT JOIN users u ON u.user_id = r.user_id
                    LEFT JOIN pvz pv ON pv.id = u.pvz_id
                    WHERE {where}
                    ORDER BY r.created_at DESC, r.id DESC
                    LIMIT :lim OFFSET :off
                    """
                ),
                {"lim": size, "off": start},
            )
        ).fetchall()
    return {
        "items": [_admin_item(row) for row in rows],
        "total": total,
        "has_more": start + len(rows) < total,
    }


async def pending_count() -> int:
    async with async_session() as session:
        await ensure_review_columns(session)
        value = (
            await session.execute(text(f"SELECT COUNT(*) FROM reviews r WHERE {ADMIN_FILTERS['wait']}"))
        ).scalar()
    return int(value or 0)


async def set_published(review_id: int, published: bool) -> bool:
    """Опубликовать или скрыть. Скрытый отзыв не попадает ни в ленту, ни в итог."""
    async with async_session() as session:
        await ensure_review_columns(session)
        found = (
            await session.execute(
                text(
                    """
                    UPDATE reviews SET is_published = :pub, hidden = :hidden
                    WHERE id = :rid
                    RETURNING id
                    """
                ),
                {"pub": bool(published), "hidden": not published, "rid": int(review_id)},
            )
        ).first()
        await session.commit()
    return bool(found)


async def set_reply(review_id: int, reply: str | None, admin_id: int) -> dict | None:
    """Ответ Drop под отзывом; None убирает его. Возвращает автора и был ли ответ раньше."""
    async with async_session() as session:
        await ensure_review_columns(session)
        before = (
            await session.execute(
                text("SELECT user_id, reply_text FROM reviews WHERE id = :rid FOR UPDATE"),
                {"rid": int(review_id)},
            )
        ).first()
        if not before:
            await session.rollback()
            return None
        await session.execute(
            text(
                """
                UPDATE reviews
                SET reply_text = CAST(:body AS TEXT),
                    replied_at = CASE WHEN CAST(:has AS BOOLEAN) THEN NOW() ELSE NULL END,
                    reply_by = CAST(:admin AS BIGINT)
                WHERE id = :rid
                """
            ),
            {
                "body": reply,
                "has": bool(reply),
                "admin": int(admin_id) if reply else None,
                "rid": int(review_id),
            },
        )
        await session.commit()
    return {
        "user_id": int(before.user_id or 0),
        "first": bool(reply) and not str(before.reply_text or "").strip(),
    }
