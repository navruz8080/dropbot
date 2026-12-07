from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.fsm.context import FSMContext
from aiogram.enums.parse_mode import ParseMode
from aiogram.exceptions import TelegramBadRequest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from services.packages_service import is_track_exists, list_user_editable_packages, user_delete_own_package, user_update_own_track


from states.tracks import TrackStates
from services.users import user_lang, get_user_language
from services.translations import translations
from database.models import Package
from database.db import async_session # ❗ ИСПРАВЛЕНО: Правильный импорт translations
from urllib.parse import quote_plus
from html import escape
from services.user_flags import get_user_flag, set_user_flag

# Google Sheets – если используешь, оставил импорт

# Клавиатуры
from keyboards.inline import (
    get_tracks_menu_keyboard,
    get_skip_description_keyboard,
    get_edit_track_keyboard,
    get_menu_only_keyboard,
    get_tracks_pagination_keyboard,
    get_tracks_history_keyboard,
    get_description_categories_keyboard,
)

tracks_router = Router()
PAGE_SIZE = 8


async def _ensure_custom_label_column(session: AsyncSession) -> None:
    await session.execute(
        text(
            """
            ALTER TABLE packages
            ADD COLUMN IF NOT EXISTS custom_label VARCHAR(120)
            """
        )
    )




# ---------------------------------------------------------
# 🛠️ ФУНКЦИЯ ПЕРЕВОДА СТАТУСА (Основана на translations)
# ---------------------------------------------------------
def translate_status(status_code: str, lang: str) -> str:
    """Преобразует технический код статуса в понятный для пользователя текст."""
    if not status_code:
        return "—"
        
    # Безопасное извлечение перевода из глобально импортированного словаря
    return translations.get("statuses", {}).get(lang, {}).get(status_code, status_code)


def _md_escape(value: str) -> str:
    """
    Мини-экранирование пользовательских строк для Markdown.
    """
    if not value:
        return ""
    for ch in ["\\", "_", "*", "`", "[", "]", "(", ")", "~", ">", "#", "+", "-", "=", "|", "{", "}", ".", "!"]:
        value = value.replace(ch, f"\\{ch}")
    return value


# ---------------------------------------------------------
# 📌 1. Меню треков (Очистка контекста)
# ---------------------------------------------------------
@tracks_router.callback_query(F.data == "menu_tracks")
@tracks_router.callback_query(F.data == "onboarding_menu_tracks")
async def menu_tracks(callback: CallbackQuery, state: FSMContext):
    await state.clear()

    user_id = callback.from_user.id
    lang = await get_user_language(user_id)

    if callback.data == "onboarding_menu_tracks":
        await set_user_flag(user_id, "onboarding_seen", True)

    await callback.answer()
    from services.parcel_widget import PILOT_USER_IDS, QUIET_REASONS, send_parcel_widget
    if user_id in PILOT_USER_IDS:
        ok, err = await send_parcel_widget(user_id)
        if not ok and err and err not in QUIET_REASONS:
            await callback.message.answer(f"Карточка не отправилась: {err}")
    await callback.message.bot.send_chat_action(callback.message.chat.id, "typing")

    try:
        await callback.message.edit_text(
            translations["messages"][lang].get("tracks_menu_title", "📦 *Ваши трек-номера*"),
            reply_markup=get_tracks_menu_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )
    except TelegramBadRequest:
        await callback.message.answer(
            translations["messages"][lang].get("tracks_menu_title", "📦 *Ваши трек-номера*"),
            reply_markup=get_tracks_menu_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )
    # Мини-подсказка в треках — только при первом входе.
    tracks_hint_shown = await get_user_flag(callback.from_user.id, "tracks_hint_seen")
    if not tracks_hint_shown:
        hint = translations["messages"][lang].get(
            "tracks_first_hint",
            "💡 Подсказка: добавьте трек-номер и описание, чтобы быстрее получать уведомления о статусе.",
        )
        await callback.message.answer(hint)
        await set_user_flag(callback.from_user.id, "tracks_hint_seen", True)


# ---------------------------------------------------------
# 📌 2. Список активных треков (только не выданные, с пагинацией)
# ---------------------------------------------------------
def _parse_page(callback_data: str, prefix: str) -> int:
    """Из callback_data вида list_tracks_p3 или tracks_history_p1 извлекает номер страницы."""
    if not callback_data or not callback_data.startswith(prefix):
        return 0
    try:
        return int(callback_data.split("_p")[-1])
    except (IndexError, ValueError):
        return 0


def _parse_history_filter(callback_data: str) -> str:
    """
    Фильтры истории:
    - tracks_history_p0 -> all
    - tracks_history_1m_p0 -> 1m
    - tracks_history_3m_p0 -> 3m
    - tracks_history_1y_p0 -> 1y
    """
    if not callback_data:
        return "all"
    if callback_data.startswith("tracks_history_1m"):
        return "1m"
    if callback_data.startswith("tracks_history_3m"):
        return "3m"
    if callback_data.startswith("tracks_history_1y"):
        return "1y"
    return "all"


def _parse_tracks_filter(callback_data: str) -> str:
    """
    Фильтры активных треков:
    - list_tracks_p0 -> all (обратная совместимость)
    - list_tracks_all_p0
    - list_tracks_transit_p0
    - list_tracks_stock_p0
    - list_tracks_ready_p0
    - list_tracks_problem_p0
    """
    if not callback_data:
        return "all"
    if callback_data.startswith("list_tracks_transit"):
        return "transit"
    if callback_data.startswith("list_tracks_stock"):
        return "stock"
    if callback_data.startswith("list_tracks_ready"):
        return "ready"
    if callback_data.startswith("list_tracks_problem"):
        return "problem"
    return "all"


@tracks_router.callback_query(F.data.startswith("list_tracks"))
async def list_tracks(callback: CallbackQuery, session: AsyncSession):
    lang = await get_user_language(callback.from_user.id)
    user_id = callback.from_user.id
    page = _parse_page(callback.data, "list_tracks")
    active_filter = _parse_tracks_filter(callback.data)
    await _ensure_custom_label_column(session)

    filter_sql_map = {
        "all": "",
        "transit": "AND UPPER(TRIM(COALESCE(status, ''))) IN ('AWAITING_IU', 'IN_TRANSIT', 'PENDING')",
        "stock": "AND UPPER(TRIM(COALESCE(status, ''))) IN ('IU_STOCK', 'AT_PVZ')",
        "ready": "AND UPPER(TRIM(COALESCE(status, ''))) = 'READY_FOR_PICKUP'",
        "problem": "AND UPPER(TRIM(COALESCE(status, ''))) IN ('CANCELED')",
    }
    extra_filter_sql = filter_sql_map.get(active_filter, "")

    # Только посылки со статусом НЕ «Выдан»
    count_query = text(f"""
        SELECT COUNT(*) FROM packages
        WHERE user_id = :uid AND (status IS NULL OR UPPER(TRIM(status)) != 'ISSUED')
        {extra_filter_sql}
    """)
    total = (await session.execute(count_query, {"uid": user_id})).scalar() or 0

    msg = translations["messages"][lang]
    filter_names = {
        "all": msg.get("tracks_filter_all", "Все"),
        "transit": msg.get("tracks_filter_transit", "В пути"),
        "stock": msg.get("tracks_filter_stock", "На складе"),
        "ready": msg.get("tracks_filter_ready", "Готово к выдаче"),
        "problem": msg.get("tracks_filter_problem", "Проблемные"),
    }
    selected_filter_name = filter_names.get(active_filter, filter_names["all"])

    if total == 0:
        empty_text = msg.get(
            "no_active_tracks_filtered",
            "📭 По фильтру «{filter}» активных треков не найдено.",
        ).format(filter=selected_filter_name)
        empty_hint = msg.get(
            "tracks_empty_hint_add",
            "Добавьте новый трек через кнопку «➕ Добавить трек-номер».",
        )
        await callback.message.edit_text(
            f"{empty_text}\n\n{empty_hint}",
            reply_markup=get_tracks_pagination_keyboard(
                lang=lang,
                page=0,
                total_pages=1,
                prefix=f"list_tracks_{active_filter}",
                active_filter=active_filter,
            ),
            parse_mode=ParseMode.MARKDOWN,
        )
        await callback.answer()
        return

    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(page, total_pages - 1)
    offset = page * PAGE_SIZE

    query = text(f"""
        SELECT id, track_number, description, status, custom_label
        FROM packages
        WHERE user_id = :uid AND (status IS NULL OR UPPER(TRIM(status)) != 'ISSUED')
        {extra_filter_sql}
        ORDER BY created_at DESC
        LIMIT :lim OFFSET :off
    """)
    rows = (await session.execute(query, {"uid": user_id, "lim": PAGE_SIZE, "off": offset})).fetchall()

    title = msg.get("active_tracks_title", "📋 *Активные треки:*")
    page_suffix = msg.get("page_of", "").format(page=page + 1, total=total_pages) if total_pages > 1 else ""
    filter_label = msg.get("tracks_active_filter_title", "Фильтр: *{filter}*").format(filter=selected_filter_name)
    text_out = title + page_suffix + "\n" + filter_label + "\n\n"
    for idx, r in enumerate(rows, start=offset + 1):
        display_status = translate_status(r.status, lang)
        desc = _md_escape(str(r.description or "—"))
        label_line = ""
        if r.custom_label:
            label_line = msg.get("track_label_line", "🏷 Метка: {label}").format(label=_md_escape(str(r.custom_label))) + "\n"
        text_out += (
            f"**{idx}.** `{r.track_number}` — {desc}\n"
            f"{label_line}"
            f"{msg.get('track_status_label', 'Статус:')} *{display_status}*\n\n"
        )

    reply_markup = get_tracks_pagination_keyboard(
        lang=lang,
        page=page,
        total_pages=total_pages,
        prefix=f"list_tracks_{active_filter}",
        active_filter=active_filter,
    )
    try:
        await callback.message.edit_text(
            text_out,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest:
        pass
    await callback.answer()


# ---------------------------------------------------------
# 📌 2b. История выданных заказов (только статус ISSUED, с пагинацией)
# ---------------------------------------------------------
@tracks_router.callback_query(F.data.startswith("tracks_history"))
async def tracks_history(callback: CallbackQuery, session: AsyncSession):
    lang = await get_user_language(callback.from_user.id)
    user_id = callback.from_user.id
    await _ensure_custom_label_column(session)
    period_filter = _parse_history_filter(callback.data)
    page = _parse_page(callback.data, "tracks_history")

    if period_filter == "1m":
        period_sql = "AND COALESCE(updated_at, created_at) >= NOW() - INTERVAL '1 month'"
        prefix = "tracks_history_1m"
    elif period_filter == "3m":
        period_sql = "AND COALESCE(updated_at, created_at) >= NOW() - INTERVAL '3 months'"
        prefix = "tracks_history_3m"
    elif period_filter == "1y":
        period_sql = "AND COALESCE(updated_at, created_at) >= NOW() - INTERVAL '1 year'"
        prefix = "tracks_history_1y"
    else:
        period_sql = ""
        prefix = "tracks_history"

    count_query = text(f"""
        SELECT COUNT(*) FROM packages
        WHERE user_id = :uid AND UPPER(TRIM(status)) = 'ISSUED'
        {period_sql}
    """)
    total = (await session.execute(count_query, {"uid": user_id})).scalar() or 0

    if total == 0:
        empty_text = translations["messages"][lang].get("no_history", "📜 История выданных заказов пока пуста.")
        empty_hint = translations["messages"][lang].get(
            "no_history_hint",
            "Когда статус станет «Выдано», посылка появится здесь автоматически.",
        )
        await callback.message.edit_text(
            f"{empty_text}\n\n{empty_hint}",
            reply_markup=get_tracks_menu_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN,
        )
        await callback.answer()
        return

    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(page, total_pages - 1)
    offset = page * PAGE_SIZE

    query = text(f"""
        SELECT id, track_number, description, status, updated_at, custom_label
        FROM packages
        WHERE user_id = :uid AND UPPER(TRIM(status)) = 'ISSUED'
        {period_sql}
        ORDER BY updated_at DESC NULLS LAST, created_at DESC
        LIMIT :lim OFFSET :off
    """)
    rows = (await session.execute(query, {"uid": user_id, "lim": PAGE_SIZE, "off": offset})).fetchall()

    msg = translations["messages"][lang]
    title = msg.get("history_title", "📜 *История выданных заказов:*")
    page_suffix = msg.get("page_of", "").format(page=page + 1, total=total_pages) if total_pages > 1 else ""
    text_out = title + page_suffix + "\n\n"
    for idx, r in enumerate(rows, start=offset + 1):
        desc = (r.description or "—").replace("*", "").replace("`", "")
        text_out += f"**{idx}.** `{r.track_number}` — {desc}\n"
        if r.custom_label:
            text_out += msg.get("track_label_line", "🏷 Метка: {label}").format(label=_md_escape(str(r.custom_label))) + "\n"
        text_out += f"_{msg.get('track_status_label', 'Статус:')} {translate_status(r.status, lang)}_\n\n"

    reply_markup = get_tracks_history_keyboard(
        lang=lang,
        page=page,
        total_pages=total_pages,
        prefix=prefix,
        active_filter=period_filter,
    )
    try:
        await callback.message.edit_text(
            text_out,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest:
        pass
    await callback.answer()


# ---------------------------------------------------------
# 📌 2c. Поиск по трек-номеру
# ---------------------------------------------------------
@tracks_router.callback_query(F.data == "search_track")
async def search_track_start(callback: CallbackQuery, state: FSMContext):
    lang = await get_user_language(callback.from_user.id)
    await state.set_state(TrackStates.search_track)
    await callback.message.edit_text(
        translations["messages"][lang].get("search_track_prompt", "🔍 Введите трек-номер или часть для поиска:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=translations["buttons"][lang].get("back", "⬅️ Назад"), callback_data="menu_tracks")]
        ]),
        parse_mode=ParseMode.MARKDOWN,
    )
    await callback.answer()


@tracks_router.message(TrackStates.search_track, F.text)
async def search_track_query(message: Message, state: FSMContext, session: AsyncSession):
    lang = await get_user_language(message.from_user.id)
    user_id = message.from_user.id
    q = (message.text or "").strip()
    if len(q) < 2:
        await message.answer(
            translations["messages"][lang].get("track_too_short", "❗ Слишком короткий запрос. Введите минимум 2 символа."),
            reply_markup=get_tracks_menu_keyboard(lang),
        )
        await state.clear()
        return

    await _ensure_custom_label_column(session)
    search_pattern = f"%{q}%"
    query = text("""
        SELECT id, track_number, description, status, custom_label
        FROM packages
        WHERE user_id = :uid AND track_number ILIKE :pattern
        ORDER BY created_at DESC
        LIMIT 20
    """)
    rows = (await session.execute(query, {"uid": user_id, "pattern": search_pattern})).fetchall()

    if not rows:
        await message.answer(
            translations["messages"][lang].get("search_track_not_found", "❌ Трек не найден."),
            reply_markup=get_tracks_menu_keyboard(lang),
        )
        await state.clear()
        return

    msg = translations["messages"][lang]
    text_out = msg.get("search_track_result", "🔍 *Результат поиска:*") + "\n\n"
    for idx, r in enumerate(rows, start=1):
        display_status = translate_status(r.status, lang)
        label_line = ""
        if r.custom_label:
            label_line = msg.get("track_label_line", "🏷 Метка: {label}").format(label=_md_escape(str(r.custom_label))) + "\n"
        text_out += (
            f"**{idx}.** `{r.track_number}` — {r.description or '—'}\n"
            f"{label_line}"
            f"{msg.get('track_status_label', 'Статус:')} *{display_status}*\n\n"
        )
    await message.answer(
        text_out,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=get_tracks_menu_keyboard(lang),
    )
    await state.clear()


# ---------------------------------------------------------
# 📌 2d. Отправка трека в поддержку
# ---------------------------------------------------------
@tracks_router.callback_query(F.data == "support_track_choose")
async def support_track_choose(callback: CallbackQuery, session: AsyncSession):
    lang = await get_user_language(callback.from_user.id)
    user_id = callback.from_user.id
    await callback.answer()

    await _ensure_custom_label_column(session)
    query = text(
        """
        SELECT id, track_number, description, status, custom_label
        FROM packages
        WHERE user_id = :uid
        ORDER BY created_at DESC
        LIMIT 20
        """
    )
    rows = (await session.execute(query, {"uid": user_id})).fetchall()
    msg = translations["messages"][lang]

    if not rows:
        empty_text = msg.get("no_tracks", "📭 У вас пока нет треков.")
        empty_hint = msg.get(
            "tracks_empty_hint_add",
            "Добавьте новый трек через кнопку «➕ Добавить трек-номер».",
        )
        await callback.message.edit_text(
            f"{empty_text}\n\n{empty_hint}",
            reply_markup=get_tracks_menu_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    keyboard_rows = []
    for row in rows:
        suffix = f" · {row.custom_label}" if row.custom_label else ""
        keyboard_rows.append(
            [
                InlineKeyboardButton(
                    text=f"{row.track_number}{suffix}"[:64],
                    callback_data=f"support_track_{row.id}",
                )
            ]
        )
    keyboard_rows.append(
        [
            InlineKeyboardButton(
                text=translations["buttons"][lang].get("back", "⬅️ Назад"),
                callback_data="menu_tracks",
            )
        ]
    )

    await callback.message.edit_text(
        msg.get("support_choose_track_prompt", "Выберите трек для отправки в поддержку:"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard_rows),
        parse_mode=ParseMode.MARKDOWN,
    )


@tracks_router.callback_query(F.data.startswith("support_track_"))
async def support_track_open_chat(callback: CallbackQuery, session: AsyncSession):
    lang = await get_user_language(callback.from_user.id)
    user_id = callback.from_user.id
    await callback.answer()

    try:
        package_id = int(callback.data.replace("support_track_", ""))
    except ValueError:
        return

    await _ensure_custom_label_column(session)
    query = text(
        """
        SELECT track_number, description, status, custom_label
        FROM packages
        WHERE id = :pid AND user_id = :uid
        """
    )
    row = (await session.execute(query, {"pid": package_id, "uid": user_id})).first()
    if not row:
        await callback.message.edit_text(
            translations["messages"][lang].get("search_track_not_found", "❌ Трек не найден."),
            reply_markup=get_tracks_menu_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    track = str(row.track_number or "—")
    desc = str(row.description or "—")
    custom_label = str(row.custom_label or "").strip()
    status = translate_status(str(row.status or ""), lang)

    prefilled = (
        f"Здравствуйте! Нужна помощь по треку.\n"
        f"Track: {track}\n"
        f"Метка: {custom_label or '-'}\n"
        f"Описание: {desc}\n"
        f"Статус: {status}\n"
        f"User ID: {user_id}"
    )
    support_url = f"https://t.me/droptj_support?text={quote_plus(prefilled)}"

    msg = translations["messages"][lang]
    card_text = (
        f"<b>{escape(msg.get('support_track_card_title', '📩 Поддержка по треку'))}</b>\n\n"
        f"<b>Track:</b> <code>{escape(track)}</code>\n"
        f"<b>{escape(msg.get('track_label_button', '🏷 Метка'))}:</b> {escape(custom_label or '—')}\n"
        f"<b>{escape(msg.get('track_status_label', 'Статус:'))}</b> {escape(status)}\n"
        f"<b>Description:</b> {escape(desc)}\n\n"
        f"{escape(msg.get('support_track_card_hint', 'Нажмите кнопку ниже.'))}"
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=msg.get("support_open_chat_button", "💬 Открыть чат с поддержкой"),
                    url=support_url,
                )
            ],
            [
                InlineKeyboardButton(
                    text=translations["buttons"][lang].get("back", "⬅️ Назад"),
                    callback_data="menu_tracks",
                )
            ],
        ]
    )

    await callback.message.edit_text(
        card_text,
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
    )


@tracks_router.callback_query(F.data == "label_track_choose")
async def label_track_choose(callback: CallbackQuery, session: AsyncSession):
    lang = await get_user_language(callback.from_user.id)
    user_id = callback.from_user.id
    await callback.answer()
    await _ensure_custom_label_column(session)

    rows = (
        await session.execute(
            text(
                """
                SELECT id, track_number, custom_label
                FROM packages
                WHERE user_id = :uid
                ORDER BY created_at DESC
                LIMIT 30
                """
            ),
            {"uid": user_id},
        )
    ).fetchall()

    if not rows:
        empty_text = translations["messages"][lang].get("no_tracks", "📭 У вас пока нет треков.")
        empty_hint = translations["messages"][lang].get(
            "tracks_empty_hint_add",
            "Добавьте новый трек через кнопку «➕ Добавить трек-номер».",
        )
        await callback.message.edit_text(
            f"{empty_text}\n\n{empty_hint}",
            reply_markup=get_tracks_menu_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    kb = []
    for row in rows:
        label = f" · {row.custom_label}" if row.custom_label else ""
        kb.append(
            [InlineKeyboardButton(text=f"{row.track_number}{label}"[:64], callback_data=f"label_track_{row.id}")]
        )
    kb.append([InlineKeyboardButton(text=translations["buttons"][lang].get("back", "⬅️ Назад"), callback_data="menu_tracks")])

    await callback.message.edit_text(
        translations["messages"][lang].get(
            "track_label_prompt_choose",
            "Выберите трек, для которого хотите задать название:",
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
        parse_mode=ParseMode.MARKDOWN,
    )


@tracks_router.callback_query(F.data.startswith("label_track_"))
async def label_track_selected(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    lang = await get_user_language(callback.from_user.id)
    try:
        package_id = int(callback.data.replace("label_track_", ""))
    except ValueError:
        return

    await state.update_data(label_track_id=package_id)
    await state.set_state(TrackStates.label_waiting_name)
    await callback.message.edit_text(
        translations["messages"][lang].get(
            "track_label_prompt_input",
            "Введите название посылки. Отправьте '-' чтобы убрать.",
        ),
        reply_markup=get_menu_only_keyboard(lang),
        parse_mode=ParseMode.MARKDOWN,
    )


@tracks_router.message(TrackStates.label_waiting_name)
async def label_track_save(message: Message, state: FSMContext, session: AsyncSession):
    lang = await get_user_language(message.from_user.id)
    await _ensure_custom_label_column(session)
    data = await state.get_data()
    package_id = data.get("label_track_id")
    if not package_id:
        await state.clear()
        return

    incoming = (message.text or "").strip()
    if incoming == "-":
        new_label = None
    else:
        new_label = incoming[:120]

    await session.execute(
        text(
            """
            UPDATE packages
            SET custom_label = :label, updated_at = NOW()
            WHERE id = :pid AND user_id = :uid
            """
        ),
        {"label": new_label, "pid": package_id, "uid": message.from_user.id},
    )
    await session.commit()
    await state.clear()

    if new_label is None:
        ok_text = translations["messages"][lang].get("track_label_cleared", "✅ Название посылки удалено.")
    else:
        ok_text = translations["messages"][lang].get("track_label_saved", "✅ Название посылки сохранено.")

    await message.answer(ok_text, reply_markup=get_tracks_menu_keyboard(lang))

# ---------------------------------------------------------
# 📌 3. Добавление нового трека — запрос ТРЕКа
# ---------------------------------------------------------
@tracks_router.callback_query(F.data == "add_track")
async def add_track(callback: CallbackQuery, state: FSMContext):
    lang = await get_user_language(callback.from_user.id)

    await state.set_state(TrackStates.waiting_track_number)

    await callback.message.edit_text(
        translations["messages"][lang].get("enter_track_number_prompt", "🔢 Введите *трек-номер*: "),
        reply_markup=get_menu_only_keyboard(lang),
        parse_mode=ParseMode.MARKDOWN
    )
    await callback.answer() # ❗ ИСПРАВЛЕНО: Ответ на коллбэк

# ---------------------------------------------------------
# 📌 4. Пользователь ввёл трек → запрос описания
# ---------------------------------------------------------
@tracks_router.message(TrackStates.waiting_track_number)
async def process_track_number(message: Message, state: FSMContext):
    track = message.text.strip()
    user_id = message.from_user.id
    lang = await get_user_language(user_id)

    # ✅ ПРОВЕРКА: трек уже существует
    if await is_track_exists(track):
        await message.answer(
            translations["messages"][lang].get("track_already_exists", "⚠️ Этот трек уже был добавлен ранее.")
        )
        return

    # ❗ дальше код БЕЗ ИЗМЕНЕНИЙ
    if len(track) < 3:
        return await message.answer(
            translations["messages"][lang].get("track_too_short", "❗ Трек слишком короткий. Попробуйте снова.")
        )

    await state.update_data(track_number=track)
    await state.update_data(allow_manual_description=False)
    await state.set_state(TrackStates.waiting_description)

    await message.answer(
        translations["messages"][lang].get(
            "enter_description_prompt",
            "📝 Выберите категорию ниже или нажмите «Другое», чтобы ввести описание вручную.",
        ),
        reply_markup=get_description_categories_keyboard(lang),
        parse_mode=ParseMode.MARKDOWN
    )


# ---------------------------------------------------------
# 📌 5. Пропуск описания (Критически важно: answer()!)
# ---------------------------------------------------------
@tracks_router.callback_query(F.data == "skip_description", TrackStates.waiting_description)
async def skip_description(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    
    await state.update_data(description="")
    
    # ❗ ИСПРАВЛЕНИЕ 1: Извлекаем user_id из коллбэка
    user_id = callback.from_user.id 
    
    # ❗ ИСПРАВЛЕНИЕ 2: Передаем user_id как второй аргумент
    await finish_track_save(callback.message, user_id, state, session) 
    
    await callback.answer()


@tracks_router.callback_query(F.data.startswith("desc_cat_"), TrackStates.waiting_description)
async def choose_description_category(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    """
    Пользователь выбрал одну из популярных категорий описания — сразу сохраняем трек.
    """
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)
    key = callback.data  # desc_cat_*
    if key == "desc_cat_other":
        await state.update_data(allow_manual_description=True)
        await callback.message.edit_text(
            translations["messages"][lang].get(
                "enter_description_manual_prompt",
                "✍️ Введите описание вручную:",
            ),
            reply_markup=get_menu_only_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN,
        )
        await callback.answer()
        return

    text_value = translations["messages"][lang].get(key)
    if not text_value:
        await callback.answer()
        return

    await state.update_data(description=text_value)
    await finish_track_save(callback.message, user_id, state, session)
    await callback.answer()

# ---------------------------------------------------------
# 📌 6. Сохранение с описанием
# ---------------------------------------------------------
@tracks_router.message(TrackStates.waiting_description)
async def process_description(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    allow_manual = bool(data.get("allow_manual_description", False))
    lang = await get_user_language(message.from_user.id)
    if not allow_manual:
        await message.answer(
            translations["messages"][lang].get(
                "description_choose_only",
                "Пожалуйста, выберите категорию или нажмите «Другое» для ручного ввода.",
            ),
            reply_markup=get_description_categories_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    await state.update_data(description=message.text.strip())
    
    # ❗ ИСПРАВЛЕНИЕ 1: Извлекаем user_id из сообщения
    user_id = message.from_user.id 
    
    # ❗ ИСПРАВЛЕНИЕ 2: Передаем user_id как второй аргумент
    await finish_track_save(message, user_id, state, session)

# ---------------------------------------------------------
# 📌 7. Сохранение в PostgreSQL
# ---------------------------------------------------------
async def finish_track_save(message: Message, user_id: int, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    
    # Теперь user_id используется из аргумента, а не извлекается из message.
    lang = await get_user_language(user_id) 

    track = data["track_number"]
    desc = data["description"] or "—"

    # Логика получения PVZ (оставлена)
    pvz_row = await session.execute(
        text("SELECT pvz_id FROM users WHERE user_id = :uid"),
        {"uid": user_id}
    )
    pvz_id = pvz_row.scalar() or 1

    # Логика INSERT (оставлена)
    await session.execute(
        text("""
            INSERT INTO packages (
                user_id,
                track_number,
                description,
                status,
                recipient_telegram_id,
                pvz_id,
                last_notified_status
            )
            VALUES (
                :uid,
                :track,
                :desc,
                'AWAITING_IU',
                :recipient,
                :pvz,
                'AWAITING_IU'
            )
        """),
        {
            "uid": user_id,
            "track": track,
            "desc": desc,
            "recipient": user_id,
            "pvz": pvz_id
        }
    )

    await session.commit()

    success_text = translations["messages"][lang].get(
        "track_added_short",
        "✅ Готово! Трек добавлен.",
    )
    await message.answer(success_text, reply_markup=get_tracks_menu_keyboard(lang), parse_mode=ParseMode.MARKDOWN)

    await state.clear()


def _editable_tracks_keyboard(rows, callback_prefix: str, lang: str) -> InlineKeyboardMarkup:
    keyboard = [
        [InlineKeyboardButton(text=row["track_number"], callback_data=f"{callback_prefix}{row['id']}")]
        for row in rows
        if row.get("track_number")
    ]
    keyboard.append(
        [InlineKeyboardButton(text=translations["buttons"][lang].get("back", "⬅️ Назад"), callback_data="menu_tracks")]
    )
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ---------------------------------------------------------
# 📌 8. Меню выбора трека для изменения
# ---------------------------------------------------------
@tracks_router.callback_query(F.data == "edit_track")
async def choose_track_to_edit(callback: CallbackQuery):
    lang = await get_user_language(callback.from_user.id)
    rows = await list_user_editable_packages(callback.from_user.id)

    if not rows:
        await callback.message.edit_text(
            translations["messages"][lang].get(
                "no_editable_tracks",
                "Можно сменить только треки, которые ещё не приняты в Китае.",
            ),
            reply_markup=get_tracks_menu_keyboard(lang),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        translations["messages"][lang].get("choose_track_to_edit_prompt", "📝 *Выберите трек:*"),
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=_editable_tracks_keyboard(rows, "edit_track_", lang),
    )
    await callback.answer()


# ---------------------------------------------------------
# 📌 9. Изменение выбранного трека
# ---------------------------------------------------------
@tracks_router.callback_query(F.data.startswith("edit_track_"))
async def edit_track_selected(callback: CallbackQuery, state: FSMContext):
    track_id = int(callback.data.replace("edit_track_", ""))
    lang = await get_user_language(callback.from_user.id)

    await state.update_data(track_id=track_id)
    await state.set_state(TrackStates.edit_waiting_new_track)

    await callback.message.edit_text(
        translations["messages"][lang].get("enter_new_track_prompt", "✏️ Введите новый трек-номер:"),
        parse_mode=ParseMode.MARKDOWN
    )
    await callback.answer()


# ---------------------------------------------------------
# 📌 10. Обновление трека
# ---------------------------------------------------------
@tracks_router.message(TrackStates.edit_waiting_new_track)
async def process_edit_track(message: Message, state: FSMContext):
    new_track = (message.text or "").strip()
    lang = await get_user_language(message.from_user.id)
    msgs = translations["messages"][lang]

    data = await state.get_data()
    track_id = data.get("track_id")
    if not track_id:
        await state.clear()
        await message.answer(
            msgs.get("track_update_error_short", "❌ Не удалось обновить трек."),
            reply_markup=get_tracks_menu_keyboard(lang),
        )
        return

    result = await user_update_own_track(message.from_user.id, int(track_id), new_track)
    await state.clear()

    err = result.get("error")
    if result.get("success"):
        msg = msgs.get("track_updated_short", "✅ Готово! Трек обновлён.")
    elif err == "conflict":
        msg = msgs.get("track_already_exists", "⚠️ Этот трек уже был добавлен ранее.")
    elif err == "too_short":
        msg = msgs.get("track_too_short", "❗ Трек слишком короткий. Попробуйте снова.")
    elif err == "locked":
        msg = msgs.get("track_edit_locked", "❌ Этот трек уже принят на складе.")
    else:
        msg = msgs.get("track_update_error_short", "❌ Не удалось обновить трек.")

    await message.answer(msg, reply_markup=get_tracks_menu_keyboard(lang))


# ---------------------------------------------------------
# 📌 11. Удаление своего трека (до приёмки на складе)
# ---------------------------------------------------------
@tracks_router.callback_query(F.data == "delete_track")
async def choose_track_to_delete(callback: CallbackQuery):
    lang = await get_user_language(callback.from_user.id)
    rows = await list_user_editable_packages(callback.from_user.id)

    if not rows:
        await callback.message.edit_text(
            translations["messages"][lang].get(
                "no_editable_tracks",
                "Можно удалить только треки, которые ещё не приняты в Китае.",
            ),
            reply_markup=get_tracks_menu_keyboard(lang),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        translations["messages"][lang].get(
            "choose_track_to_delete_prompt",
            "🗑 *Какой трек удалить?*",
        ),
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=_editable_tracks_keyboard(rows, "delete_track_", lang),
    )
    await callback.answer()


@tracks_router.callback_query(F.data.startswith("delete_track_yes_"))
async def delete_track_confirmed(callback: CallbackQuery):
    lang = await get_user_language(callback.from_user.id)
    msgs = translations["messages"][lang]
    package_id = int(callback.data.replace("delete_track_yes_", ""))
    result = await user_delete_own_package(callback.from_user.id, package_id)

    if result.get("success"):
        text_out = msgs.get("track_deleted_short", "✅ Трек удалён.")
    elif result.get("error") == "locked":
        text_out = msgs.get("track_edit_locked", "❌ Этот трек уже принят на складе.")
    else:
        text_out = msgs.get("track_delete_error_short", "❌ Не удалось удалить трек.")

    await callback.message.edit_text(text_out, reply_markup=get_tracks_menu_keyboard(lang))
    await callback.answer()


@tracks_router.callback_query(F.data.startswith("delete_track_"))
async def delete_track_selected(callback: CallbackQuery):
    lang = await get_user_language(callback.from_user.id)
    msgs = translations["messages"][lang]
    package_id = int(callback.data.replace("delete_track_", ""))

    rows = await list_user_editable_packages(callback.from_user.id)
    row = next((r for r in rows if r["id"] == package_id), None)
    if not row:
        await callback.message.edit_text(
            msgs.get("track_edit_locked", "❌ Этот трек уже принят на складе."),
            reply_markup=get_tracks_menu_keyboard(lang),
        )
        await callback.answer()
        return

    confirm = msgs.get(
        "track_delete_confirm",
        "Удалить трек <b>{track}</b>?\nЭто нельзя отменить.",
    ).format(track=escape(str(row["track_number"])))

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=msgs.get("delete_track_confirm_button", "🗑 Да, удалить"),
                    callback_data=f"delete_track_yes_{package_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=translations["buttons"][lang].get("back", "⬅️ Назад"),
                    callback_data="delete_track",
                )
            ],
        ]
    )
    await callback.message.edit_text(confirm, parse_mode=ParseMode.HTML, reply_markup=keyboard)
    await callback.answer()