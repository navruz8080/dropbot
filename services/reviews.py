from typing import List, Dict, Any, Optional

from sqlalchemy import text

from database.db import async_session


async def get_published_reviews(limit: int = 5, offset: int = 0) -> List[Dict[str, Any]]:
    """
    Получить опубликованные отзывы для публичного раздела бота.
    """
    from services.review_store import ensure_review_columns

    async with async_session() as session:
        await ensure_review_columns(session)
        query = text(
            """
            SELECT
                r.id,
                r.rating,
                r.comment,
                r.created_at,
                u.full_name,
                u.username
            FROM reviews r
            LEFT JOIN users u ON u.user_id = r.user_id
            WHERE r.is_published = TRUE
              AND COALESCE(r.hidden, FALSE) = FALSE
            ORDER BY r.created_at DESC
            LIMIT :lim OFFSET :off
            """
        )
        rows = (
            await session.execute(query, {"lim": limit, "off": offset})
        ).fetchall()

    results: List[Dict[str, Any]] = []
    for row in rows:
        full_name = row.full_name or ""
        short_name = full_name.strip()
        if short_name:
            parts = short_name.split()
            if len(parts) > 1:
                short_name = f"{parts[0]} {parts[1][0]}."
            else:
                short_name = parts[0]
        username = row.username or None

        results.append(
            {
                "id": row.id,
                "rating": row.rating,
                "comment": row.comment or "",
                "created_at": row.created_at,
                "short_name": short_name,
                "username": username,
            }
        )

    return results


async def get_user_reviewable_packages(user_id: int) -> List[Dict[str, Any]]:
    """
    Список посылок пользователя со статусом ISSUED, по которым еще нет отзыва.
    """
    async with async_session() as session:
        query = text(
            """
            SELECT
                p.id,
                p.track_number,
                p.description,
                p.updated_at,
                p.created_at
            FROM packages p
            WHERE
                p.user_id = :uid
                AND UPPER(TRIM(p.status)) = 'ISSUED'
                AND NOT EXISTS (
                    SELECT 1
                    FROM reviews r
                    WHERE r.package_id = p.id
                      AND r.user_id = p.user_id
                )
            ORDER BY p.updated_at DESC NULLS LAST, p.created_at DESC
            """
        )
        rows = (await session.execute(query, {"uid": user_id})).fetchall()

    return [
        {
            "id": row.id,
            "track_number": row.track_number,
            "description": row.description or "",
            "updated_at": row.updated_at,
            "created_at": row.created_at,
        }
        for row in rows
    ]


async def create_review(
    user_id: int,
    package_id: int,
    rating: int,
    comment: Optional[str] = None,
) -> int:
    """
    Создать отзыв пользователя по конкретной посылке (старый путь через меню бота).
    Возвращает ID созданного отзыва.

    Правило то же, что в Mini App: низкая оценка с текстом ждёт проверки,
    администраторы узнают о любой низкой оценке.
    """
    from services.review_rules import COMMENT_LIMIT, is_low, publish_now

    body = (comment or "").strip()[:COMMENT_LIMIT]
    async with async_session() as session:
        query = text(
            """
            INSERT INTO reviews (user_id, package_id, rating, comment, is_published)
            VALUES (:uid, :pid, :rating, :comment, :published)
            RETURNING id
            """
        )
        result = await session.execute(
            query,
            {
                "uid": user_id,
                "pid": package_id,
                "rating": int(rating),
                "comment": body,
                "published": publish_now(int(rating), body),
            },
        )
        review_id = result.scalar_one()
        author = (
            await session.execute(
                text(
                    """
                    SELECT u.full_name, u.user_code, pv.name AS pvz
                    FROM users u LEFT JOIN pvz pv ON pv.id = u.pvz_id
                    WHERE u.user_id = :uid
                    """
                ),
                {"uid": user_id},
            )
        ).first()
        await session.commit()

    if is_low(int(rating)):
        try:
            from services.review_notify import notify_admins_low_review

            await notify_admins_low_review(
                int(rating),
                body,
                getattr(author, "full_name", ""),
                getattr(author, "user_code", ""),
                getattr(author, "pvz", ""),
            )
        except Exception as error:
            print(f"❌ Низкая оценка {review_id}: администраторы не оповещены ({type(error).__name__})")

    return review_id


async def get_pending_reviews(limit: int = 20) -> List[Dict[str, Any]]:
    """
    Получить отзывы, ожидающие модерации (is_published = FALSE).
    Используется в админ-панели.
    """
    async with async_session() as session:
        query = text(
            """
            SELECT
                r.id,
                r.user_id,
                r.package_id,
                r.rating,
                r.comment,
                r.created_at,
                u.full_name,
                u.username
            FROM reviews r
            LEFT JOIN users u ON u.user_id = r.user_id
            WHERE r.is_published = FALSE
            ORDER BY r.created_at DESC
            LIMIT :lim
            """
        )
        rows = (await session.execute(query, {"lim": limit})).fetchall()

    return [
        {
            "id": row.id,
            "user_id": row.user_id,
            "package_id": row.package_id,
            "rating": row.rating,
            "comment": row.comment or "",
            "created_at": row.created_at,
            "full_name": row.full_name or "",
            "username": row.username or "",
        }
        for row in rows
    ]


async def set_review_published(review_id: int, published: bool) -> None:
    """
    Обновить флаг публикации отзыва.
    """
    async with async_session() as session:
        query = text(
            """
            UPDATE reviews
            SET is_published = :published
            WHERE id = :rid
            """
        )
        await session.execute(
            query,
            {
                "published": published,
                "rid": review_id,
            },
        )
        await session.commit()

