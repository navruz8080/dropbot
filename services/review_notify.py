"""Оповещения по отзывам: администраторам о низкой оценке, автору об ответе Drop."""
from __future__ import annotations

from services.review_rules import low_review_alert

ADMIN_START_PARAM = "adminreviews"
OPEN_LABEL = "Открыть отзывы"


async def notify_admins_low_review(
    rating: int,
    comment: str | None,
    full_name: str | None,
    user_code: str | None,
    pvz: str | None,
) -> int:
    """Пишет каждому администратору. Возвращает, скольким дошло."""
    from services.admin_access import bot_admin_ids
    from services.forum_miniapp import mini_app_url
    from services.tg_http import tg_send_message

    body = low_review_alert(rating, comment, full_name, user_code, pvz)
    markup = {"inline_keyboard": [[{"text": OPEN_LABEL, "url": mini_app_url(ADMIN_START_PARAM)}]]}
    sent = 0
    for admin_id in sorted(bot_admin_ids()):
        try:
            if await tg_send_message(admin_id, body, markup):
                sent += 1
        except Exception as error:
            print(f"❌ Низкая оценка: администратору {admin_id} не отправлено ({type(error).__name__})")
    return sent


async def notify_author_reply(user_id: int, review_id: int) -> None:
    """Строка в уведомлениях Mini App: «Drop ответил на ваш отзыв»."""
    from services.inbox import deliver_note

    await deliver_note(int(user_id), "review_reply", {"review_id": int(review_id)})
