from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums.parse_mode import ParseMode

import html

from services.users import get_user_language
from services.translations import translations
from services.reviews import (
    get_published_reviews,
    get_user_reviewable_packages,
    create_review,
)
from states.reviews import ReviewStates
from aiogram.fsm.context import FSMContext


reviews_router = Router()


def _rating_to_stars(rating: int) -> str:
    rating = max(1, min(5, int(rating)))
    return "⭐" * rating + "☆" * (5 - rating)


@reviews_router.callback_query(F.data == "menu_reviews")
async def menu_reviews(callback: CallbackQuery):
    """
    Публичный раздел с отзывами: последние опубликованные + кнопка «Оставить отзыв».
    """
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)
    await callback.answer()

    msg = translations["messages"][lang]

    reviews = await get_published_reviews(limit=5)

    parts = [msg.get("reviews_title", "<b>⭐ Отзывы клиентов</b>"), ""]

    if not reviews:
        parts.append(msg.get("reviews_empty", "Пока нет опубликованных отзывов."))
    else:
        for idx, r in enumerate(reviews, start=1):
            stars = _rating_to_stars(r["rating"])
            comment = html.escape(r["comment"]).strip() or msg.get(
                "reviews_no_comment", "Без текста."
            )
            author = r["short_name"] or msg.get("reviews_anonymous", "Клиент")
            line = f"<b>{idx}.</b> {stars}\n{comment}\n<i>{author}</i>\n"
            parts.append(line)

    text = "\n".join(parts)

    buttons_cfg = translations["buttons"][lang]

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=msg.get("reviews_leave_button", "✍️ Оставить отзыв"),
                    callback_data="leave_review",
                )
            ],
            [
                InlineKeyboardButton(
                    text=buttons_cfg.get("back", "⬅️ Назад"),
                    callback_data="menu",
                )
            ],
        ]
    )

    await callback.message.edit_text(
        text,
        reply_markup=keyboard,
        parse_mode=ParseMode.HTML,
    )


@reviews_router.callback_query(F.data == "leave_review")
async def leave_review_start(callback: CallbackQuery, state: FSMContext):
    """
    Старт процесса оставления отзыва: выбираем посылку со статусом ISSUED без отзыва.
    """
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)
    await callback.answer()

    msg = translations["messages"][lang]
    buttons_cfg = translations["buttons"][lang]

    packages = await get_user_reviewable_packages(user_id)

    if not packages:
        await callback.message.edit_text(
            msg.get(
                "reviews_no_packages",
                "У вас нет посылок, по которым можно оставить отзыв.",
            ),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=buttons_cfg.get("back", "⬅️ Назад"),
                            callback_data="menu_reviews",
                        )
                    ]
                ]
            ),
            parse_mode=ParseMode.HTML,
        )
        return

    if len(packages) == 1:
        package_id = packages[0]["id"]
        await state.update_data(package_id=package_id)
        await state.set_state(ReviewStates.waiting_rating)
        await _ask_rating(callback.message, lang)
        return

    # Несколько посылок — предлагаем выбрать по треку
    rows = []
    for p in packages[:10]:
        track = p["track_number"]
        desc = p["description"] or ""
        label = f"{track}" if not desc else f"{track} — {desc[:30]}"
        rows.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"review_pkg_{p['id']}",
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text=buttons_cfg.get("back", "⬅️ Назад"),
                callback_data="menu_reviews",
            )
        ]
    )

    await callback.message.edit_text(
        msg.get(
            "reviews_choose_package",
            "Выберите посылку, по которой хотите оставить отзыв:",
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode=ParseMode.HTML,
    )


@reviews_router.callback_query(F.data.startswith("review_pkg_"))
async def choose_package_for_review(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)
    await callback.answer()

    try:
        package_id = int(callback.data.replace("review_pkg_", ""))
    except ValueError:
        return

    await state.update_data(package_id=package_id)
    await state.set_state(ReviewStates.waiting_rating)
    await _ask_rating(callback.message, lang)


async def _ask_rating(message: Message, lang: str):
    msg = translations["messages"][lang]

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⭐ 1", callback_data="review_rate_1"),
                InlineKeyboardButton(text="⭐ 2", callback_data="review_rate_2"),
                InlineKeyboardButton(text="⭐ 3", callback_data="review_rate_3"),
            ],
            [
                InlineKeyboardButton(text="⭐ 4", callback_data="review_rate_4"),
                InlineKeyboardButton(text="⭐ 5", callback_data="review_rate_5"),
            ],
        ]
    )

    await message.edit_text(
        msg.get(
            "reviews_ask_rating",
            "Поставьте, пожалуйста, оценку от 1 до 5 звёзд:",
        ),
        reply_markup=keyboard,
        parse_mode=ParseMode.HTML,
    )


@reviews_router.callback_query(ReviewStates.waiting_rating, F.data.startswith("review_rate_"))
async def set_rating(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)
    await callback.answer()

    try:
        rating = int(callback.data.replace("review_rate_", ""))
    except ValueError:
        rating = 5

    await state.update_data(rating=rating)
    await state.set_state(ReviewStates.waiting_comment)

    msg = translations["messages"][lang]
    buttons_cfg = translations["buttons"][lang]

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=buttons_cfg.get("skip_comment", "➡️ Пропустить"),
                    callback_data="review_skip_comment",
                )
            ],
            [
                InlineKeyboardButton(
                    text=buttons_cfg.get("back", "⬅️ Назад"),
                    callback_data="menu_reviews",
                )
            ],
        ]
    )

    await callback.message.edit_text(
        msg.get(
            "reviews_ask_comment",
            "Напишите, пожалуйста, короткий комментарий (или нажмите «Пропустить»):",
        ),
        reply_markup=keyboard,
        parse_mode=ParseMode.HTML,
    )


@reviews_router.callback_query(ReviewStates.waiting_comment, F.data == "review_skip_comment")
async def skip_comment(callback: CallbackQuery, state: FSMContext):
    await _save_review_and_thank(callback.message, callback.from_user.id, state, comment="")
    await callback.answer()


@reviews_router.message(ReviewStates.waiting_comment)
async def receive_comment(message: Message, state: FSMContext):
    comment = (message.text or "").strip()
    await _save_review_and_thank(message, message.from_user.id, state, comment=comment)


async def _save_review_and_thank(
    message: Message,
    user_id: int,
    state: FSMContext,
    comment: str,
):
    lang = await get_user_language(user_id)
    data = await state.get_data()
    package_id = data.get("package_id")
    rating = int(data.get("rating", 5))

    if not package_id:
        await state.clear()
        return

    await create_review(
        user_id=user_id,
        package_id=package_id,
        rating=rating,
        comment=comment,
    )

    await state.clear()

    msg = translations["messages"][lang]
    buttons_cfg = translations["buttons"][lang]

    text = msg.get(
        "reviews_thanks",
        "Спасибо за ваш отзыв! Нам очень важно ваше мнение 💙",
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=buttons_cfg.get("back_to_menu", "🏠 Вернуться в меню"),
                    callback_data="menu",
                )
            ]
        ]
    )

    await message.answer(
        text,
        reply_markup=keyboard,
        parse_mode=ParseMode.HTML,
    )

