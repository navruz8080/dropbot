"""Карточка после выдачи: «посылки получены, оцените выдачу»."""
from __future__ import annotations

from services.parcel_widget import (
    CAPTION_LIMIT,
    UNREACHABLE,
    chat_language,
    is_unreachable,
    post_widget_body,
)
from services import parcel_widget
from services.parcel_widget_html import html_fits
from services.parcel_widget_text import review_headline, review_ui
from services.review_widget_html import review_html

__all__ = [
    "NOT_PILOT",
    "PREVIEW_COUNT",
    "review_request",
    "send_review_notice",
    "wants_review_card",
]

NOT_PILOT = "not pilot"
PREVIEW_COUNT = 3
# Mini App: форма /reviews/write; цифра после review — выбранные в карточке звёзды.
START_PARAM = "review"


def wants_review_card(chat_id: int | None) -> bool:
    """Карточку после выдачи шлём любому клиенту с валидным chat_id."""
    try:
        return int(chat_id or 0) > 0
    except (TypeError, ValueError):
        return False


def _review_url() -> str:
    from services.forum_miniapp import mini_app_url

    return mini_app_url(START_PARAM)


def review_request(
    chat_id: int,
    count: int,
    lang: str | None = "ru",
    with_caption: bool | None = None,
) -> dict | None:
    """Тело запроса sendWidget. None, если карточка не влезла в лимит площадки."""
    html = review_html(count, _review_url(), lang)
    if not html_fits(html):
        return None
    body = {"chat_id": int(chat_id), "html": html, "width": 0, "height": 0}
    if parcel_widget.SEND_CAPTION if with_caption is None else with_caption:
        body["caption"] = review_headline(count, lang)[:CAPTION_LIMIT]
    return body


async def send_review_notice(chat_id: int, count: int) -> tuple[bool, str]:
    """Карточка с оценкой после выдачи; не ушла — та же фраза текстом с кнопкой.

    Возвращает (доставлено, чем): "widget", "text", NOT_PILOT, UNREACHABLE или текст ошибки.
    """
    from services.tg_http import tg_send_message

    if not wants_review_card(chat_id):
        return False, NOT_PILOT
    target = int(chat_id)
    lang = await chat_language(target)
    ok, error = await post_widget_body(review_request(target, count, lang))
    if ok:
        return True, "widget"
    if is_unreachable(error):
        return False, UNREACHABLE
    print(f"❌ Карточка отзыва для {target} не ушла ({error}), шлём текстом")
    markup = {"inline_keyboard": [[{"text": review_ui(lang)["button"], "url": _review_url()}]]}
    if await tg_send_message(target, review_headline(count, lang), markup):
        return True, "text"
    return False, error or "send failed"
