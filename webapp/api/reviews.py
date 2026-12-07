"""
API: отзывы клиентов.
"""
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from services import review_store
from services.review_notify import notify_admins_low_review
from services.review_rules import COMMENT_LIMIT, FEED_PAGE, TextTooLong, clean_text
from webapp.auth import TelegramUser, get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reviews", tags=["reviews"])

# Коды ошибок: текст для человека подставляет Mini App на его языке.
_SUBMIT_ERRORS = {
    review_store.NOTHING_TO_RATE: (404, "Оценить можно после выдачи посылки"),
    review_store.ALREADY_RATED: (409, "Эту выдачу вы уже оценили"),
}


class ReviewItem(BaseModel):
    id: int
    full_name: Optional[str]
    rating: int
    comment: Optional[str]
    created_at: Optional[datetime]


class SubmitReviewRequest(BaseModel):
    rating: int
    comment: Optional[str] = None
    # Старые сборки Mini App присылают посылку; выдачу теперь определяет сервер.
    package_id: Optional[int] = None


class ReviewablePackage(BaseModel):
    id: int
    track_number: str
    description: Optional[str]
    custom_label: Optional[str]
    issued_at: Optional[datetime] = None


@router.get("/feed")
async def get_feed(
    offset: int = Query(0, ge=0),
    limit: int = Query(FEED_PAGE, ge=1, le=100),
    user: TelegramUser = Depends(get_current_user),
):
    """Итог по оценкам, отзывы с текстом и отзыв самого клиента."""
    return await review_store.feed(user.id, offset=offset, limit=limit)


@router.get("/published", response_model=list[ReviewItem])
async def get_published_reviews(user: TelegramUser = Depends(get_current_user)):
    """Прежний формат ленты для уже открытых старых сборок Mini App."""
    data = await review_store.feed(user.id, offset=0, limit=30)
    return [
        ReviewItem(
            id=item["id"],
            full_name=item["name"],
            rating=item["rating"],
            comment=item["comment"],
            created_at=item["created_at"],
        )
        for item in data["items"]
    ]


@router.get("/reviewable", response_model=list[ReviewablePackage])
async def get_reviewable_packages(user: TelegramUser = Depends(get_current_user)):
    """Свежая выдача без оценки: пусто или одна запись."""
    return [ReviewablePackage(**item) for item in await review_store.reviewable(user.id)]


@router.post("/submit")
async def submit_review(body: SubmitReviewRequest, user: TelegramUser = Depends(get_current_user)):
    if not (1 <= body.rating <= 5):
        raise HTTPException(status_code=400, detail={"code": "rating", "message": "Поставьте оценку от 1 до 5"})
    try:
        comment = clean_text(body.comment, COMMENT_LIMIT)
    except TextTooLong:
        raise HTTPException(
            status_code=400,
            detail={"code": "long", "message": f"Сократите текст до {COMMENT_LIMIT} знаков"},
        )
    try:
        saved = await review_store.submit(user.id, body.rating, comment)
    except review_store.ReviewError as error:
        status, message = _SUBMIT_ERRORS.get(error.code, (400, "Не удалось отправить отзыв"))
        raise HTTPException(status_code=status, detail={"code": error.code, "message": message})

    if saved["low"]:
        try:
            await notify_admins_low_review(
                body.rating, comment, saved["full_name"], saved["user_code"], saved["pvz"]
            )
        except Exception:
            # Отзыв уже сохранён: сбой оповещения не должен показать клиенту ошибку.
            logger.exception("review %s: admins were not notified", saved["id"])
    return {"ok": True, "published": saved["published"]}
