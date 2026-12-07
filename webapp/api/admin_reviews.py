"""Админ API Mini App: проверка отзывов и ответы Drop."""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from services import review_store
from services.admin_access import is_bot_admin
from services.review_notify import notify_author_reply
from services.review_rules import REPLY_LIMIT, TextTooLong, clean_text
from webapp.auth import TelegramUser, get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/reviews", tags=["admin-reviews"])


def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


class PublishRequest(BaseModel):
    published: bool


class ReplyRequest(BaseModel):
    text: Optional[str] = None


@router.get("")
async def admin_reviews(
    kind: str = Query("wait"),
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    if kind not in review_store.ADMIN_FILTERS:
        raise HTTPException(status_code=400, detail="Неизвестный фильтр")
    return await review_store.admin_list(kind, offset=offset, limit=limit)


@router.post("/{review_id}/publish")
async def admin_review_publish(
    review_id: int,
    body: PublishRequest,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    if not await review_store.set_published(review_id, body.published):
        raise HTTPException(status_code=404, detail="Отзыв не найден")
    logger.info("admin %s set review %s published=%s", user.id, review_id, body.published)
    return {"ok": True}


@router.post("/{review_id}/reply")
async def admin_review_reply(
    review_id: int,
    body: ReplyRequest,
    user: TelegramUser = Depends(get_current_user),
):
    """Пустой текст убирает ответ."""
    _require_admin(user)
    try:
        reply = clean_text(body.text, REPLY_LIMIT)
    except TextTooLong:
        raise HTTPException(status_code=400, detail=f"Сократите ответ до {REPLY_LIMIT} знаков")
    result = await review_store.set_reply(review_id, reply, user.id)
    if result is None:
        raise HTTPException(status_code=404, detail="Отзыв не найден")
    logger.info("admin %s %s reply on review %s", user.id, "set" if reply else "removed", review_id)
    if result["first"] and result["user_id"]:
        try:
            await notify_author_reply(result["user_id"], review_id)
        except Exception:
            # Ответ сохранён; автор увидит его в разделе отзывов и без уведомления.
            logger.exception("review %s: author was not notified about the reply", review_id)
    return {"ok": True}
