from database.db import Base 
from aiogram import Router, F, Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, func
from sqlalchemy import text as sql_text
from database.db import async_session
from keyboards.admin_keyboard import (
    admin_main_kb,
    admin_back_kb,
    admin_broadcast_confirm_kb,
    admin_add_package_session_kb,
    admin_main_inline_kb,
)
from states import AdminBroadcast, AdminSearchUser, AdminAddPackage, AdminQuickAdd
from handlers.menu import show_user_menu
from datetime import datetime
from services.admin_export import (
    export_users_to_excel,
    export_orders_to_excel,
    export_packages_to_excel,
    export_referrals_to_excel,
)
from services.admin_reports import ISSUED_REF_BONUS_SQL
from services.admin_packages import (
    admin_add_package_to_user,
    get_top_users_for_quick_add,
    admin_delete_package,
    promote_awaiting_package_to_iu_stock,
)
from services.admin_access import is_bot_admin
from services.admin_user_lookup import (
    lookup_users_for_package_add,
    lookup_users_for_profile_search,
)
from html import escape
import asyncio
from services.telegram_safe import safe_send_message, safe_send_media
from services.additional_services import (
    get_service_requests,
    update_service_request_status,
    get_service_item,
    status_label as service_status_label,
)
from services.market_admin import (
    list_pending_market_listings,
    get_market_listing,
    set_market_listing_status,
    first_photo_path,
    category_label as market_category_label,
)

admin_router = Router()
LAST_BROADCAST_DRAFTS: dict[int, dict] = {}


async def _safe_callback_answer(callback: CallbackQuery, text: str | None = None, **kwargs) -> None:
    """Игнорирует просроченный/недействительный callback (старая кнопка в чате)."""
    try:
        await callback.answer(text, **kwargs)
    except TelegramBadRequest:
        pass


def _is_admin(user) -> bool:
    """Проверка админа по ID или username."""
    return is_bot_admin(user)


ADMIN_PACKAGE_CATEGORIES = {
    "clothes": "Одежда",
    "accessories": "Аксессуары",
    "shoes": "Обувь",
    "gadgets": "Гаджеты",
}


def _admin_package_category_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="👕 Одежда", callback_data="admin_add_pkg_cat_clothes"),
                InlineKeyboardButton(text="🎒 Аксессуары", callback_data="admin_add_pkg_cat_accessories"),
            ],
            [
                InlineKeyboardButton(text="👟 Обувь", callback_data="admin_add_pkg_cat_shoes"),
                InlineKeyboardButton(text="📱 Гаджеты", callback_data="admin_add_pkg_cat_gadgets"),
            ],
        ]
    )


_QA_CANCEL_TEXTS = {
    "⬅️ Назад в админ-панель",
    "❌ Отменить",
    "❌ Отменить рассылку",
    "✅ Завершить добавление",
}


async def _edit_or_answer(message_obj, text: str, reply_markup=None, parse_mode: str = "HTML") -> None:
    """Фильтры админки правят то же сообщение; с reply-кнопки — новое."""
    try:
        await message_obj.edit_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
        return
    except TelegramBadRequest:
        pass
    except Exception:
        pass
    await message_obj.answer(text, reply_markup=reply_markup, parse_mode=parse_mode)


def _qa_category_keyboard(last_key: str | None = None) -> InlineKeyboardMarkup:
    """Категории для быстрого добавления (с пропуском и подсветкой последней)."""
    def lbl(key: str, base: str) -> str:
        return ("✅ " if key == last_key else "") + base

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=lbl("clothes", "👕 Одежда"), callback_data="qadd_cat_clothes"),
                InlineKeyboardButton(text=lbl("accessories", "🎒 Аксессуары"), callback_data="qadd_cat_accessories"),
            ],
            [
                InlineKeyboardButton(text=lbl("shoes", "👟 Обувь"), callback_data="qadd_cat_shoes"),
                InlineKeyboardButton(text=lbl("gadgets", "📱 Гаджеты"), callback_data="qadd_cat_gadgets"),
            ],
            [InlineKeyboardButton(text="⏭ Пропустить", callback_data="qadd_cat_skip")],
        ]
    )


def _qa_user_keyboard(users: list) -> InlineKeyboardMarkup:
    """Кнопки пользователей: '<код> · <имя> · <кол-во>'. Код впереди для матчинга с фото."""
    rows = []
    for u in users:
        code = (u.get("user_code") or "").strip()
        name = (u.get("full_name") or f"ID {u['user_id']}").strip()
        cnt = u.get("cnt") or 0
        if code:
            label = f"{code} · {name} · {cnt}"
        else:
            label = f"{name} · {cnt}"
        if len(label) > 60:
            label = label[:57] + "…"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"qadd_u_{u['user_id']}")])
    rows.append([InlineKeyboardButton(text="🔍 Другой пользователь", callback_data="qadd_manual")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _orders_filter_keyboard(selected_period: str = "all") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=("✅ " if selected_period == "all" else "") + "Все время",
                    callback_data="admin_orders_f_all",
                ),
                InlineKeyboardButton(
                    text=("✅ " if selected_period == "today" else "") + "Сегодня",
                    callback_data="admin_orders_f_today",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=("✅ " if selected_period == "7d" else "") + "7 дней",
                    callback_data="admin_orders_f_7d",
                ),
                InlineKeyboardButton(
                    text=("✅ " if selected_period == "30d" else "") + "30 дней",
                    callback_data="admin_orders_f_30d",
                ),
            ],
            [
                InlineKeyboardButton(text="📥 Экспорт всех заказов (XLSX)", callback_data="admin_export_orders"),
            ],
            [
                InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_main"),
            ],
        ]
    )


def _packages_filter_keyboard(period: str = "all", status: str = "all") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=("✅ " if period == "all" else "") + "Все время",
                    callback_data=f"admin_packages_f_all_{status}",
                ),
                InlineKeyboardButton(
                    text=("✅ " if period == "today" else "") + "Сегодня",
                    callback_data=f"admin_packages_f_today_{status}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=("✅ " if period == "7d" else "") + "7 дней",
                    callback_data=f"admin_packages_f_7d_{status}",
                ),
                InlineKeyboardButton(
                    text=("✅ " if period == "30d" else "") + "30 дней",
                    callback_data=f"admin_packages_f_30d_{status}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=("✅ " if status == "all" else "") + "Все",
                    callback_data=f"admin_packages_f_{period}_all",
                ),
                InlineKeyboardButton(
                    text=("✅ " if status == "ready" else "") + "READY",
                    callback_data=f"admin_packages_f_{period}_ready",
                ),
                InlineKeyboardButton(
                    text=("✅ " if status == "issued" else "") + "ISSUED",
                    callback_data=f"admin_packages_f_{period}_issued",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=("✅ " if status == "awaiting" else "") + "AWAITING",
                    callback_data=f"admin_packages_f_{period}_awaiting",
                ),
                InlineKeyboardButton(
                    text=("✅ " if status == "stock" else "") + "IU_STOCK",
                    callback_data=f"admin_packages_f_{period}_stock",
                ),
                InlineKeyboardButton(
                    text=("✅ " if status == "transit" else "") + "IN_TRANSIT",
                    callback_data=f"admin_packages_f_{period}_transit",
                ),
            ],
            [
                InlineKeyboardButton(text="📥 Экспорт всех посылок (XLSX)", callback_data="admin_export_packages"),
            ],
            [
                InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_main"),
            ],
        ]
    )


def _admin_user_quick_actions_kb(user_id: int) -> InlineKeyboardMarkup:
    """Инлайн-кнопки быстрых действий по найденному пользователю."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="➕ Добавить посылку", callback_data=f"admin_u_add_{user_id}"),
            ],
            [
                InlineKeyboardButton(text="📄 Его треки", callback_data=f"admin_u_tr_{user_id}"),
                InlineKeyboardButton(text="👥 Его рефералы", callback_data=f"admin_u_rf_{user_id}"),
            ],
        ]
    )


def _admin_services_filters_kb(active_status: str = "new", requests: list[dict] | None = None) -> InlineKeyboardMarkup:
    reqs = requests or []
    rows = [
        [
            InlineKeyboardButton(
                text=("✅ " if active_status == "new" else "") + "Новые",
                callback_data="admin_services_req_new",
            ),
            InlineKeyboardButton(
                text=("✅ " if active_status == "in_progress" else "") + "В работе",
                callback_data="admin_services_req_in_progress",
            ),
            InlineKeyboardButton(
                text=("✅ " if active_status == "done" else "") + "Готово",
                callback_data="admin_services_req_done",
            ),
            InlineKeyboardButton(
                text=("✅ " if active_status == "all" else "") + "Все",
                callback_data="admin_services_req_all",
            ),
        ]
    ]

    for req in reqs[:10]:
        rid = int(req["id"])
        rows.append(
            [
                InlineKeyboardButton(text=f"#{rid} ▶️", callback_data=f"admin_services_set_{rid}_in_progress"),
                InlineKeyboardButton(text="✅", callback_data=f"admin_services_set_{rid}_done"),
                InlineKeyboardButton(text="❌", callback_data=f"admin_services_set_{rid}_cancelled"),
            ]
        )

    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _render_admin_service_requests(message_obj, status_filter: str = "new"):
    status_arg = None if status_filter == "all" else status_filter
    requests = await get_service_requests(limit=10, status=status_arg)

    if not requests:
        text = "🧩 <b>Заявки на доп. услуги</b>\n\n<i>Заявки не найдены.</i>"
        await _edit_or_answer(
            message_obj,
            text,
            reply_markup=_admin_services_filters_kb(status_filter, []),
        )
        return

    lines = ["🧩 <b>Заявки на доп. услуги</b>\n"]
    for idx, req in enumerate(requests, 1):
        item = get_service_item(str(req["service_key"]))
        service_name = item.title.get("ru", req["service_key"]) if item else str(req["service_key"])
        status_name = service_status_label(str(req["status"]), "ru")
        created = req["created_at"].strftime("%Y-%m-%d %H:%M") if req.get("created_at") else "—"
        lines.append(
            f"<b>{idx}.</b> ID <code>#{req['id']}</code> | User <code>{req['user_id']}</code>\n"
            f"Трек: <code>{escape(str(req['track_number']))}</code>\n"
            f"Услуга: {escape(service_name)} | Статус: <b>{escape(status_name)}</b>\n"
            f"Сумма: <b>{req['final_price']:.2f} сомони</b> | {created}\n"
        )

    await _edit_or_answer(
        message_obj,
        "\n".join(lines),
        reply_markup=_admin_services_filters_kb(status_filter, requests),
    )


def _broadcast_segment_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="♻️ Повторить последнюю", callback_data="admin_bcast_use_last")],
            [InlineKeyboardButton(text="👥 Все пользователи", callback_data="admin_bcast_seg_all")],
            [
                InlineKeyboardButton(text="🇷🇺 RU", callback_data="admin_bcast_seg_lang_ru"),
                InlineKeyboardButton(text="🇹🇯 TJ", callback_data="admin_bcast_seg_lang_tj"),
                InlineKeyboardButton(text="🇺🇿 UZ", callback_data="admin_bcast_seg_lang_uz"),
            ],
            [InlineKeyboardButton(text="😴 Неактивные > 3 мес", callback_data="admin_bcast_seg_inactive")],
            [InlineKeyboardButton(text="📍 По ПВЗ", callback_data="admin_bcast_seg_pvz")],
            [InlineKeyboardButton(text="❌ Отменить", callback_data="admin_cancel_broadcast")],
        ]
    )


def _broadcast_pvz_keyboard(pvz_rows) -> InlineKeyboardMarkup:
    rows = []
    for pvz_id, name, users_count in pvz_rows:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"📍 {name} ({users_count})",
                    callback_data=f"admin_bcast_pvz_{pvz_id}",
                )
            ]
        )

    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_bcast_back_segment")])
    rows.append([InlineKeyboardButton(text="❌ Отменить", callback_data="admin_cancel_broadcast")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _render_admin_orders(message_obj, period: str = "all"):
    date_sql = ""
    period_label = "все время"
    if period == "today":
        date_sql = "WHERE created_at::date = CURRENT_DATE"
        period_label = "сегодня"
    elif period == "7d":
        date_sql = "WHERE created_at >= NOW() - INTERVAL '7 days'"
        period_label = "7 дней"
    elif period == "30d":
        date_sql = "WHERE created_at >= NOW() - INTERVAL '30 days'"
        period_label = "30 дней"

    async with async_session() as session:
        check_columns_query = sql_text(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name = 'orders'
            AND column_name IN ('id', 'price', 'route')
            """
        )
        columns_result = await session.execute(check_columns_query)
        existing_columns = {row[0] for row in columns_result.fetchall()}
        required_columns = {"id", "price", "route"}
        missing_columns = required_columns - existing_columns
        if missing_columns:
            await message_obj.answer(
                f"⚠️ Ошибка: В таблице 'orders' отсутствуют колонки: {', '.join(missing_columns)}.",
                reply_markup=admin_main_kb(),
            )
            return

        orders_query = sql_text(
            f"""
            SELECT id, price, route, created_at
            FROM orders
            {date_sql}
            ORDER BY id DESC
            LIMIT 10
            """
        )
        orders_result = await session.execute(orders_query)
        orders = orders_result.fetchall()

    if not orders:
        text = f"📦 <b>Заказы ({escape(period_label)})</b>\n\n<i>Заказы не найдены в базе данных.</i>"
    else:
        order_lines = []
        for i, o in enumerate(orders):
            route = escape(str(o[2] or "Не указано"))
            date_str = o[3].strftime("%Y-%m-%d") if o[3] else "Нет"
            order_lines.append(
                f"<b>{i+1}.</b> ID: <code>{o[0]}</code> | Маршрут: {route} | "
                f"Цена: {float(o[1] or 0):.2f} USD | Дата: {escape(date_str)}"
            )
        order_list = "\n".join(order_lines)
        text = (
            f"📦 <b>Последние 10 заказов ({escape(period_label)})</b>\n\n"
            f"{order_list}\n\n"
            "<i>Полный список заказов можно экспортировать.</i>"
        )

    await _edit_or_answer(message_obj, text, reply_markup=_orders_filter_keyboard(period), parse_mode="HTML")


async def _render_admin_packages(message_obj, period: str = "all", status_token: str = "all"):
    date_sql = ""
    period_label = "все время"
    if period == "today":
        date_sql = "p.created_at::date = CURRENT_DATE"
        period_label = "сегодня"
    elif period == "7d":
        date_sql = "p.created_at >= NOW() - INTERVAL '7 days'"
        period_label = "7 дней"
    elif period == "30d":
        date_sql = "p.created_at >= NOW() - INTERVAL '30 days'"
        period_label = "30 дней"

    status_map = {
        "all": None,
        "ready": "READY_FOR_PICKUP",
        "issued": "ISSUED",
        "awaiting": "AWAITING_IU",
        "stock": "IU_STOCK",
        "transit": "IN_TRANSIT",
    }
    status_value = status_map.get(status_token)
    status_label = status_value or "ALL"

    where_parts = []
    if date_sql:
        where_parts.append(date_sql)
    if status_value:
        where_parts.append("UPPER(TRIM(p.status)) = :status")
    where_clause = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    async with async_session() as session:
        query = sql_text(
            f"""
            SELECT
                p.id,
                p.track_number,
                u.full_name,
                p.status,
                p.created_at
            FROM packages p
            LEFT JOIN users u ON p.user_id = u.user_id
            {where_clause}
            ORDER BY p.created_at DESC
            LIMIT 10
            """
        )
        params = {"status": status_value} if status_value else {}
        result = await session.execute(query, params)
        packages = result.fetchall()

    if not packages:
        text = (
            f"📮 <b>Посылки ({escape(period_label)}, {escape(status_label)})</b>\n\n"
            "<i>Посылки не найдены в базе данных.</i>"
        )
    else:
        package_lines = []
        for i, p in enumerate(packages):
            track = escape(str(p[1] or "Нет"))
            full_name = escape(str(p[2] or "Без ФИО"))
            status = escape(str(p[3] or "Не указан"))
            date_str = p[4].strftime("%Y-%m-%d") if p[4] else "Нет"
            package_lines.append(
                f"<b>{i+1}.</b> Трек: <code>{track}</code> | {full_name} | "
                f"Статус: {status} | Дата: {escape(date_str)}"
            )
        package_list = "\n".join(package_lines)
        text = (
            f"📮 <b>Последние 10 посылок ({escape(period_label)}, {escape(status_label)})</b>\n\n"
            f"{package_list}\n\n"
            "<i>Полный список посылок можно экспортировать.</i>"
        )

    await _edit_or_answer(
        message_obj,
        text,
        reply_markup=_packages_filter_keyboard(period, status_token),
        parse_mode="HTML",
    )


# ================================
# 🔐 Вход в админ-панель (без изменений)
# ================================
async def _show_admin_home(message_obj) -> None:
    pending_market = len(await list_pending_market_listings(limit=100))
    await message_obj.answer(
        "🔐 <b>Админ-панель</b>\n\n"
        "Кнопки ниже — быстрый доступ к заявкам.\n"
        "Остальные разделы — в меню под полем ввода.",
        reply_markup=admin_main_inline_kb(pending_market),
        parse_mode="HTML",
    )
    # Отдельное сообщение нужно, чтобы показать ReplyKeyboard (Telegram не принимает пустой текст).
    await message_obj.answer("📋 Меню админки:", reply_markup=admin_main_kb())


@admin_router.message(F.text == "/admin")
async def admin_panel(message: Message):
    if not _is_admin(message.from_user):
        return
    await _show_admin_home(message)

# --------------------------------------------------------------------------------
# 📊 Статистика
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "📊 Статистика")
async def stats(message: Message):
    if not _is_admin(message.from_user):
        return

    async with async_session() as session:
        users_table = Base.metadata.tables['users']
        total_users = await session.scalar(
            select(func.count()).select_from(users_table)
        )

        # ✅ ИСПРАВЛЕНИЕ: Используем прямой SQL запрос для работы с таблицей orders
        # Структура таблицы из schema.sql: id, user_id, route, total_volume, total_weight, price, created_at
        
        # Проверяем наличие колонки price через SQL запрос
        try:
            check_column_query = sql_text("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'orders' AND column_name = 'price'
            """)
            column_exists = await session.scalar(check_column_query)
            
            if column_exists:
                # Получаем сумму цен
                total_income_query = sql_text("SELECT COALESCE(SUM(price), 0) FROM orders")
                total_income = await session.scalar(total_income_query) or 0
            else:
                total_income = 0
                await message.answer("⚠️ Внимание: Колонка 'price' отсутствует в таблице 'orders'. Доход установлен в 0.", reply_markup=admin_main_kb())
                return
        except Exception as e:
            print(f"❌ Ошибка при проверке колонки price: {e}")
            total_income = 0
        
        # Получаем количество заказов
        total_orders_query = sql_text("SELECT COUNT(*) FROM orders")
        total_orders = await session.scalar(total_orders_query) or 0
        total_income = total_income or 0
        
        # Получаем статистику по посылкам
        total_packages_query = sql_text("SELECT COUNT(*) FROM packages")
        total_packages = await session.scalar(total_packages_query) or 0
        
        # Сколько пользователей пришли по реферальной ссылке
        total_invited_query = sql_text(
            "SELECT COUNT(*) FROM users WHERE referral_id IS NOT NULL"
        )
        total_invited = await session.scalar(total_invited_query) or 0

        # Сколько уникальных реферёров активны (пригласили хотя бы 1)
        total_referrers_query = sql_text(
            "SELECT COUNT(DISTINCT referral_id) FROM users WHERE referral_id IS NOT NULL"
        )
        total_referrers = await session.scalar(total_referrers_query) or 0

        # Бонусы с выдач: 5% веса выданных посылок приглашённых (как в Mini App)
        total_bonus_query = sql_text(
            f"""
            SELECT COALESCE(SUM({ISSUED_REF_BONUS_SQL}), 0)
            FROM packages p
            JOIN users u ON u.user_id = p.user_id
            WHERE u.referral_id IS NOT NULL
            """
        )
        total_bonus = await session.scalar(total_bonus_query) or 0

    text = (
        f"📊 <b>Общая статистика</b>\n\n"
        f"👥 Пользователей: <b>{total_users}</b>\n"
        f"📦 Больших заказов: <b>{total_orders}</b>\n"
        f"📮 Посылок: <b>{total_packages}</b>\n\n"
        f"🔗 Приглашено по реферальной ссылке: <b>{total_invited}</b>\n"
        f"👤 Активных реферёров: <b>{total_referrers}</b>\n"
        f"🎁 Выдано бонусов: <b>{total_bonus:.2f} кг</b>\n\n"
        f"💰 Доход от заказов: <b>{total_income:.2f} USD</b>"
    )

    await message.answer(text, reply_markup=admin_main_kb(), parse_mode="HTML")

# --------------------------------------------------------------------------------
# 👤 Пользователи (УЖЕ ИСПРАВЛЕНО)
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "👤 Пользователи")
async def admin_users(message: Message):
    if not _is_admin(message.from_user):
        return

    async with async_session() as session:
        users_table = Base.metadata.tables['users']
        
        stmt = select(
            users_table.c.full_name, 
            users_table.c.phone,        # <-- Используем phone
            users_table.c.user_id       # <-- Используем user_id
        ).order_by(users_table.c.user_id.desc()).limit(10) # <-- ИСПРАВЛЕНО: id -> user_id
        
        users_result = await session.execute(stmt)
        users = users_result.all()

    if not users:
        text = "👤 <b>Последние пользователи</b>\n\n<i>Пользователи не найдены в базе данных.</i>"
    else:
        user_list = "\n".join([
            f"<b>{i+1}.</b> {escape(str(u.full_name or 'Нет ФИО'))} | "
            f"{escape(str(u.phone or 'Нет тел.'))} | ID: <code>{u.user_id}</code>"
            for i, u in enumerate(users)
        ])
        text = (
            "👤 <b>Последние 10 пользователей</b>\n\n"
            f"{user_list}\n\n"
            "<i>Для экспорта всех пользователей нажмите кнопку ниже.</i>"
        )
        
    export_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📥 Экспорт всех пользователей (XLSX)", callback_data="admin_export_users")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_main")] 
    ])

    await message.answer(text, reply_markup=export_kb, parse_mode="HTML")

# --------------------------------------------------------------------------------
# 📦 Заказы
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "📦 Заказы")
async def admin_orders(message: Message):
    if not _is_admin(message.from_user):
        return
    await _render_admin_orders(message, period="all")


# --------------------------------------------------------------------------------
# 📮 Посылки
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "📮 Посылки")
async def admin_packages(message: Message):
    if not _is_admin(message.from_user):
        return
    await _render_admin_packages(message, period="all", status_token="all")


@admin_router.callback_query(F.data.startswith("admin_orders_f_"))
async def admin_orders_filter(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    period = callback.data.replace("admin_orders_f_", "")
    await callback.answer()
    await _render_admin_orders(callback.message, period=period)


@admin_router.callback_query(F.data.startswith("admin_packages_f_"))
async def admin_packages_filter(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    payload = callback.data.replace("admin_packages_f_", "")
    parts = payload.split("_", 1)
    period = parts[0] if parts else "all"
    status_token = parts[1] if len(parts) > 1 else "all"
    await callback.answer()
    await _render_admin_packages(callback.message, period=period, status_token=status_token)


# --------------------------------------------------------------------------------
# 🎁 Рефералы
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "🎁 Рефералы")
async def admin_referrals(message: Message):
    if not _is_admin(message.from_user):
        return

    async with async_session() as session:
        query = sql_text(f"""
            SELECT 
                u_ref.user_id AS referrer_id,
                u_ref.full_name AS referrer_name,
                u_inv.user_id AS invited_id,
                u_inv.full_name AS invited_name,
                COALESCE(SUM({ISSUED_REF_BONUS_SQL}), 0) AS total_bonus,
                COUNT(p.id) FILTER (
                    WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                ) AS issued_count,
                MAX(p.updated_at) FILTER (
                    WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                ) AS last_bonus_at
            FROM users u_inv
            JOIN users u_ref ON u_inv.referral_id = u_ref.user_id
            LEFT JOIN packages p ON p.user_id = u_inv.user_id
            GROUP BY u_ref.user_id, u_ref.full_name, u_inv.user_id, u_inv.full_name
            ORDER BY last_bonus_at DESC NULLS LAST, u_inv.user_id DESC
            LIMIT 10
        """)
        
        result = await session.execute(query)
        referrals = result.fetchall()
        
        # Общая статистика
        stats_query = sql_text(f"""
            SELECT 
                (SELECT COUNT(DISTINCT referral_id) FROM users WHERE referral_id IS NOT NULL) as total_referrers,
                (SELECT COUNT(*) FROM users WHERE referral_id IS NOT NULL) as total_invited,
                (
                    SELECT COALESCE(SUM({ISSUED_REF_BONUS_SQL}), 0)
                    FROM packages p
                    JOIN users u ON u.user_id = p.user_id
                    WHERE u.referral_id IS NOT NULL
                ) as total_bonus
        """)
        stats_result = await session.execute(stats_query)
        stats = stats_result.first()

    if not referrals:
        text = "🎁 <b>Реферальные связи</b>\n\n<i>Реферальные связи не найдены в базе данных.</i>"
    else:
        ref_list = "\n".join([
            f"<b>{i+1}.</b> {escape(str(r[1] or f'ID: {r[0]}'))} → {escape(str(r[3] or f'ID: {r[2]}'))} | "
            f"Бонусов: {float(r[4] or 0):.2f} кг | Выдач: {int(r[5] or 0)} | "
            f"Последнее: {r[6].strftime('%Y-%m-%d') if r[6] else 'Нет'}"
            for i, r in enumerate(referrals)
        ])
        text = (
            f"🎁 <b>Реферальная программа</b>\n\n"
            f"📊 <b>Статистика:</b>\n"
            f"• Приглашающих: {stats[0] or 0}\n"
            f"• Приглашенных: {stats[1] or 0}\n"
            f"• Всего бонусов: {float(stats[2] or 0):.2f} кг\n\n"
            f"<b>Последние 10 начислений:</b>\n\n"
            f"{ref_list}\n\n"
            "<i>Полный список можно экспортировать.</i>"
        )
        
    export_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📥 Экспорт всех рефералов (XLSX)", callback_data="admin_export_referrals")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_main")] 
    ])

    await message.answer(text, reply_markup=export_kb, parse_mode="HTML")


# --------------------------------------------------------------------------------
# 🧩 Заявки на доп. услуги
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "🧩 Услуги (заявки)")
async def admin_services_requests(message: Message):
    if not _is_admin(message.from_user):
        return
    await _render_admin_service_requests(message, status_filter="new")


@admin_router.callback_query(F.data.startswith("admin_services_req_"))
async def admin_services_requests_filter(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    status_filter = callback.data.replace("admin_services_req_", "")
    await callback.answer()
    await _render_admin_service_requests(callback.message, status_filter=status_filter)


@admin_router.callback_query(F.data.startswith("admin_services_set_"))
async def admin_services_set_status(callback: CallbackQuery, bot: Bot):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    payload = callback.data.replace("admin_services_set_", "")
    parts = payload.split("_", 1)
    if len(parts) != 2:
        await callback.answer()
        return
    try:
        request_id = int(parts[0])
    except ValueError:
        await callback.answer()
        return
    new_status = parts[1]

    updated = await update_service_request_status(request_id, new_status)
    if not updated:
        await callback.answer("Заявка не найдена", show_alert=True)
        return

    status_text = service_status_label(str(updated["status"]), "ru")
    notify_text = (
        "🧩 Статус заявки на доп. услугу обновлён.\n\n"
        f"Заявка: #{updated['id']}\n"
        f"Трек: {updated['track_number']}\n"
        f"Новый статус: {status_text}"
    )
    await safe_send_message(
        bot=bot,
        chat_id=int(updated["user_id"]),
        text=notify_text,
    )
    await callback.answer("Статус обновлён")
    await _render_admin_service_requests(callback.message, status_filter="all")


# --------------------------------------------------------------------------------
# 🛒 Маркет (заявки)
# --------------------------------------------------------------------------------
def _admin_market_list_kb(listings) -> InlineKeyboardMarkup:
    rows = []
    for item in listings[:15]:
        lid = int(item["id"])
        title = escape(str(item["title"]))[:40]
        rows.append(
            [InlineKeyboardButton(text=f"#{lid} {title}", callback_data=f"admin_market_open_{lid}")]
        )
    rows.append([InlineKeyboardButton(text="🔄 Обновить", callback_data="admin_market_refresh")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _admin_market_actions_kb(listing_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Одобрить", callback_data=f"admin_market_approve_{listing_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"admin_market_reject_{listing_id}"),
            ],
            [InlineKeyboardButton(text="⬅️ К списку", callback_data="admin_market_refresh")],
        ]
    )


async def _render_admin_market_requests(message_obj):
    listings = await list_pending_market_listings()
    if not listings:
        text = "🛒 <b>Маркет (заявки)</b>\n\n<i>Новых объявлений нет.</i>"
    else:
        lines = [f"🛒 <b>Маркет (заявки)</b>\n\nОжидают: <b>{len(listings)}</b>\n"]
        for idx, item in enumerate(listings[:10], 1):
            price = item.get("price")
            price_txt = f"{float(price):,.0f} {item.get('currency') or 'TJS'}" if price is not None else "—"
            lines.append(
                f"<b>{idx}.</b> #{item['id']} — {escape(str(item['title']))}\n"
                f"🏷 {escape(market_category_label(item.get('category')))} | "
                f"Продавец: {escape(str(item.get('seller_name') or item.get('user_id')))} | {price_txt}\n"
            )
        text = "\n".join(lines)

    await message_obj.answer(
        text,
        parse_mode="HTML",
        reply_markup=_admin_market_list_kb(listings),
    )


@admin_router.message(F.text == "🛒 Маркет (заявки)")
async def admin_market_requests(message: Message):
    if not _is_admin(message.from_user):
        return
    await _render_admin_market_requests(message)


@admin_router.callback_query(F.data == "admin_market_menu")
async def admin_market_menu_callback(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    await callback.answer()
    await _render_admin_market_requests(callback.message)


@admin_router.callback_query(F.data == "admin_market_refresh")
async def admin_market_refresh(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    await callback.answer()
    await _render_admin_market_requests(callback.message)


@admin_router.callback_query(F.data.startswith("admin_market_open_"))
async def admin_market_open(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    listing_id = int(callback.data.replace("admin_market_open_", ""))
    listing = await get_market_listing(listing_id)
    if not listing or listing.get("status") != "pending":
        await callback.answer("Заявка не найдена или уже обработана", show_alert=True)
        return

    price = listing.get("price")
    price_txt = f"{float(price):,.0f} {listing.get('currency') or 'TJS'}" if price is not None else "—"
    caption = (
        f"🛒 <b>Заявка #{listing_id}</b>\n\n"
        f"📦 {escape(str(listing.get('title') or ''))}\n"
        f"🏷 {escape(market_category_label(listing.get('category')))}\n"
        f"📍 {escape(str(listing.get('description') or '—'))}\n"
        f"💰 {price_txt}\n"
        f"👤 {escape(str(listing.get('seller_name') or listing.get('user_id')))}\n"
        f"📞 {escape(str(listing.get('contact') or '—'))}"
    )
    kb = _admin_market_actions_kb(listing_id)
    photo = first_photo_path(listing)

    await callback.answer()
    if callback.message:
        try:
            await callback.message.delete()
        except Exception:
            pass
        if photo:
            await callback.message.answer_photo(
                FSInputFile(photo),
                caption=caption,
                parse_mode="HTML",
                reply_markup=kb,
            )
        else:
            await callback.message.answer(caption, parse_mode="HTML", reply_markup=kb)


@admin_router.callback_query(F.data.startswith("admin_market_approve_"))
async def admin_market_approve(callback: CallbackQuery, bot: Bot):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    listing_id = int(callback.data.replace("admin_market_approve_", ""))
    row = await set_market_listing_status(listing_id, "approved")
    if not row:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    await safe_send_message(
        bot=bot,
        chat_id=int(row["user_id"]),
        text=f"✅ Ваше объявление «{row['title']}» одобрено и опубликовано в Маркете.",
    )
    await callback.answer("Одобрено")
    if callback.message:
        try:
            await callback.message.edit_caption(
                caption=f"✅ Заявка #{listing_id} одобрена",
                reply_markup=_admin_market_actions_kb(listing_id),
            )
        except Exception:
            await callback.message.answer(f"✅ Заявка #{listing_id} одобрена.")


@admin_router.callback_query(F.data.startswith("admin_market_reject_"))
async def admin_market_reject(callback: CallbackQuery, bot: Bot):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    listing_id = int(callback.data.replace("admin_market_reject_", ""))
    row = await set_market_listing_status(listing_id, "rejected", reason="Отклонено администратором")
    if not row:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    await safe_send_message(
        bot=bot,
        chat_id=int(row["user_id"]),
        text=f"❌ Ваше объявление «{row['title']}» отклонено модератором.",
    )
    await callback.answer("Отклонено")
    if callback.message:
        try:
            await callback.message.edit_caption(
                caption=f"❌ Заявка #{listing_id} отклонена",
                reply_markup=_admin_market_actions_kb(listing_id),
            )
        except Exception:
            await callback.message.answer(f"❌ Заявка #{listing_id} отклонена.")


# --------------------------------------------------------------------------------
# 🔍 Поиск пользователя
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "🔍 Поиск пользователя")
async def admin_search_user(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    
    await state.set_state(AdminSearchUser.waiting_for_query)
    await message.answer(
        "🔍 <b>Поиск пользователя</b>\n\n"
        "Отправьте:\n"
        "• ID пользователя (число)\n"
        "• Или номер телефона\n"
        "• Или часть ФИО\n\n"
        "<i>Для отмены нажмите «❌ Отменить» или «⬅️ Назад в админ-панель».</i>",
        reply_markup=admin_back_kb(),
        parse_mode="HTML",
    )


# --------------------------------------------------------------------------------
# 📥 Меню экспортов
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "📥 Экспорты")
async def admin_exports_menu(message: Message):
    if not _is_admin(message.from_user):
        return
    
    text = (
        "📥 <b>Экспорт данных в Excel</b>\n\n"
        "Выберите, что хотите экспортировать:"
    )
    
    export_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Пользователи", callback_data="admin_export_users")],
        [InlineKeyboardButton(text="📦 Заказы", callback_data="admin_export_orders")],
        [InlineKeyboardButton(text="📮 Посылки", callback_data="admin_export_packages")],
        [InlineKeyboardButton(text="🎁 Рефералы", callback_data="admin_export_referrals")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back_to_main")]
    ])
    
    await message.answer(text, reply_markup=export_kb, parse_mode="HTML")


# --------------------------------------------------------------------------------
# ⤵️ ОБРАБОТЧИКИ INLINE-КНОПОК И ЭКСПОРТА
# --------------------------------------------------------------------------------

@admin_router.callback_query(F.data == "admin_export_users")
async def export_users_handler(callback: CallbackQuery, bot: Bot):
    if not _is_admin(callback.from_user):
        return
    
    await callback.answer("⏳ Генерирую файл...", show_alert=False)
    
    try:
        filepath = await export_users_to_excel()
        file = FSInputFile(filepath)
        await bot.send_document(
            callback.from_user.id,
            document=file,
            caption="📥 <b>Экспорт пользователей</b>\n\nФайл готов!",
            parse_mode="HTML",
        )
        await callback.message.delete()
    except Exception as e:
        await callback.message.answer(f"❌ Ошибка при экспорте: {str(e)}", reply_markup=admin_main_kb())
        print(f"Export error: {e}")

@admin_router.callback_query(F.data == "admin_export_orders")
async def export_orders_handler(callback: CallbackQuery, bot: Bot):
    if not _is_admin(callback.from_user):
        return
    
    await callback.answer("⏳ Генерирую файл...", show_alert=False)
    
    try:
        filepath = await export_orders_to_excel()
        file = FSInputFile(filepath)
        await bot.send_document(
            callback.from_user.id,
            document=file,
            caption="📥 <b>Экспорт заказов</b>\n\nФайл готов!",
            parse_mode="HTML",
        )
        await callback.message.delete()
    except Exception as e:
        await callback.message.answer(f"❌ Ошибка при экспорте: {str(e)}", reply_markup=admin_main_kb())
        print(f"Export error: {e}")

@admin_router.callback_query(F.data == "admin_export_packages")
async def export_packages_handler(callback: CallbackQuery, bot: Bot):
    if not _is_admin(callback.from_user):
        return
    
    await callback.answer("⏳ Генерирую файл...", show_alert=False)
    
    try:
        filepath = await export_packages_to_excel()
        file = FSInputFile(filepath)
        await bot.send_document(
            callback.from_user.id,
            document=file,
            caption="📥 <b>Экспорт посылок</b>\n\nФайл готов!",
            parse_mode="HTML",
        )
        await callback.message.delete()
    except Exception as e:
        await callback.message.answer(f"❌ Ошибка при экспорте: {str(e)}", reply_markup=admin_main_kb())
        print(f"Export error: {e}")

@admin_router.callback_query(F.data == "admin_export_referrals")
async def export_referrals_handler(callback: CallbackQuery, bot: Bot):
    if not _is_admin(callback.from_user):
        return
    
    await callback.answer("⏳ Генерирую файл...", show_alert=False)
    
    try:
        filepath = await export_referrals_to_excel()
        file = FSInputFile(filepath)
        await bot.send_document(
            callback.from_user.id,
            document=file,
            caption="📥 <b>Экспорт рефералов</b>\n\nФайл готов!",
            parse_mode="HTML",
        )
        await callback.message.delete()
    except Exception as e:
        await callback.message.answer(f"❌ Ошибка при экспорте: {str(e)}", reply_markup=admin_main_kb())
        print(f"Export error: {e}")
    
@admin_router.callback_query(F.data == "admin_back_to_main")
async def back_to_main_from_inline(callback: CallbackQuery):
    """Возврат в главное меню админки из Inline-клавиатуры."""
    if _is_admin(callback.from_user):
        try:
            await callback.message.delete()
        except Exception:
            pass
        await _show_admin_home(callback.message)
        await callback.answer()

# --------------------------------------------------------------------------------
# 📨 Логика рассылки (FSM)
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "📨 Рассылка")
async def broadcast_start(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return

    await state.set_state(AdminBroadcast.waiting_for_segment)
    await state.update_data(is_search=False, is_package_add=False)  # только рассылка

    await message.answer(
        "📨 <b>Сегментная рассылка</b>\n\nВыберите сегмент получателей:",
        reply_markup=_broadcast_segment_keyboard(),
        parse_mode="HTML",
    )


@admin_router.callback_query(F.data == "admin_bcast_back_segment", AdminBroadcast.waiting_for_segment)
async def broadcast_back_to_segment(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    await callback.message.edit_text(
        "📨 <b>Сегментная рассылка</b>\n\nВыберите сегмент получателей:",
        reply_markup=_broadcast_segment_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@admin_router.callback_query(F.data == "admin_bcast_seg_pvz", AdminBroadcast.waiting_for_segment)
async def broadcast_choose_pvz_segment(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    async with async_session() as session:
        result = await session.execute(
            sql_text(
                """
                SELECT p.id, p.name, COUNT(u.user_id) AS users_count
                FROM pvz p
                LEFT JOIN users u ON u.pvz_id = p.id
                WHERE COALESCE(p.is_active, TRUE)
                GROUP BY p.id, p.name
                ORDER BY p.id
                """
            )
        )
        pvz_rows = result.fetchall()

    if not pvz_rows:
        await callback.answer("ПВЗ не найдены", show_alert=True)
        return

    await callback.message.edit_text(
        "📍 <b>Выберите ПВЗ для рассылки</b>",
        reply_markup=_broadcast_pvz_keyboard(pvz_rows),
        parse_mode="HTML",
    )
    await callback.answer()


@admin_router.callback_query(F.data.startswith("admin_bcast_pvz_"), AdminBroadcast.waiting_for_segment)
async def broadcast_set_pvz_segment(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    try:
        pvz_id = int(callback.data.replace("admin_bcast_pvz_", ""))
    except ValueError:
        await callback.answer()
        return

    async with async_session() as session:
        row = (
            await session.execute(
                sql_text("SELECT id, name FROM pvz WHERE id = :pvz_id"),
                {"pvz_id": pvz_id},
            )
        ).first()

    if not row:
        await callback.answer("ПВЗ не найден", show_alert=True)
        return

    await state.update_data(
        broadcast_segment="pvz",
        broadcast_pvz_id=pvz_id,
        broadcast_segment_label=f"ПВЗ: {row[1]}",
    )
    await state.set_state(AdminBroadcast.waiting_for_text)
    await callback.message.answer(
        f"✅ Сегмент выбран: <b>ПВЗ: {escape(str(row[1]))}</b>\n\n"
        "✍ Отправьте текст или медиафайл (с подписью) для рассылки.\n"
        "<i>Текст будет отправлен в режиме HTML.</i>",
        reply_markup=admin_back_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@admin_router.callback_query(F.data.startswith("admin_bcast_seg_"), AdminBroadcast.waiting_for_segment)
async def broadcast_set_segment(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    segment_token = callback.data.replace("admin_bcast_seg_", "")
    segment = "all"
    segment_lang = None
    segment_label = "Все пользователи"

    if segment_token.startswith("lang_"):
        segment = "language"
        segment_lang = segment_token.replace("lang_", "")
        segment_label = f"Язык: {segment_lang.upper()}"
    elif segment_token == "inactive":
        segment = "inactive"
        segment_label = "Неактивные > 3 месяцев"
    elif segment_token == "giveaway":
        segment = "giveaway"
        segment_label = "Конкурс (с рефералами, не участвующие)"
    elif segment_token == "giveaway_no_ref":
        segment = "giveaway_no_ref"
        segment_label = "Конкурс (0 рефералов — мотивировать пригласить)"
    elif segment_token == "all":
        segment = "all"
        segment_label = "Все пользователи"
    else:
        await callback.answer()
        return

    await state.update_data(
        broadcast_segment=segment,
        broadcast_lang=segment_lang,
        broadcast_segment_label=segment_label,
        broadcast_giveaway_btn=(segment in ("giveaway", "giveaway_no_ref")),
    )
    await state.set_state(AdminBroadcast.waiting_for_text)
    await callback.message.answer(
        f"✅ Сегмент выбран: <b>{escape(segment_label)}</b>\n\n"
        "✍ Отправьте текст или медиафайл (с подписью) для рассылки.\n"
        "<i>Текст будет отправлен в режиме HTML.</i>",
        reply_markup=admin_back_kb(),
        parse_mode="HTML",
    )
    await callback.answer()

@admin_router.message(AdminSearchUser.waiting_for_query)
async def admin_search_user_query(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    if (message.text or "") in _QA_CANCEL_TEXTS:
        await state.clear()
        await message.answer("🔐 Админ-панель", reply_markup=admin_main_kb())
        return
    if not message.text:
        await message.answer(
            "Отправьте текстом: ID пользователя, телефон или часть ФИО.",
            reply_markup=admin_back_kb(),
        )
        return
    await search_user_result(message, state)


@admin_router.message(AdminBroadcast.waiting_for_text)
async def admin_broadcast_collect_text(message: Message, state: FSMContext):
    """Текст/медиа рассылки. Поиск больше не сидит в этом состоянии."""
    if not _is_admin(message.from_user):
        return
    if (message.text or "") in _QA_CANCEL_TEXTS:
        await state.clear()
        await message.answer("🔐 Админ-панель", reply_markup=admin_main_kb())
        return
    await broadcast_confirm_internal(message, state)


async def search_user_result(message: Message, state: FSMContext):
    """Обработка результата поиска пользователя."""
    if not message.text:
        return
    search_term = message.text.strip()

    async with async_session() as session:
        users = await lookup_users_for_profile_search(session, search_term)

    if not users:
        await state.clear()
        await message.answer(
            "❌ Пользователи не найдены. Попробуйте другой запрос.",
            reply_markup=admin_main_kb()
        )
        return

    if len(users) == 1:
        # Нашли одного — показываем карточку и очищаем состояние
        await state.clear()
        user = users[0]
        async with async_session() as session:
            orders_count = await session.scalar(
                sql_text("SELECT COUNT(*) FROM orders WHERE user_id = :uid"),
                {"uid": user[0]}
            ) or 0
            packages_count = await session.scalar(
                sql_text("SELECT COUNT(*) FROM packages WHERE user_id = :uid"),
                {"uid": user[0]}
            ) or 0
            referrals_count = await session.scalar(
                sql_text("SELECT COUNT(*) FROM users WHERE referral_id = :uid"),
                {"uid": user[0]}
            ) or 0

        safe_full_name = escape(str(user[1] or "Не указано"))
        safe_phone = escape(str(user[2] or "Не указан"))
        safe_username = escape(str(user[3] or "Не указан"))
        registered = user[5].strftime("%Y-%m-%d %H:%M:%S") if user[5] else "Не указана"
        user_code = user[6] if len(user) > 6 else None
        code_line = f"\n<b>Код:</b> <code>{user_code}</code>" if user_code else ""

        text = (
            "👤 <b>Информация о пользователе</b>\n\n"
            f"<b>ID:</b> <code>{user[0]}</code>{code_line}\n"
            f"<b>ФИО:</b> {safe_full_name}\n"
            f"<b>Телефон:</b> {safe_phone}\n"
            f"<b>Username:</b> @{safe_username}\n"
            f"<b>Бонусный баланс:</b> {float(user[4] or 0):.2f} кг\n"
            f"<b>Дата регистрации:</b> {escape(registered)}\n\n"
            "<b>Статистика:</b>\n"
            f"• Заказов: {orders_count}\n"
            f"• Посылок: {packages_count}\n"
            f"• Приглашённых: {referrals_count}"
        )
        await message.answer(
            text,
            parse_mode="HTML",
            reply_markup=_admin_user_quick_actions_kb(int(user[0])),
        )
        await message.answer("📋 Меню админки:", reply_markup=admin_main_kb())
        return

    # Нашли несколько — оставляем поиск и клавиатуру отмены, не главное меню
    await state.set_state(AdminSearchUser.waiting_for_query)
    user_list = "\n".join(
        f"<b>{i+1}.</b> {escape(str(u[1] or 'Нет ФИО'))} | "
        f"{escape(str(u[2] or 'Нет тел.'))} | "
        + (f"[{u[6]}] | " if len(u) > 6 and u[6] else "")
        + f"ID: <code>{u[0]}</code>"
        for i, u in enumerate(users)
    )
    text = (
        f"🔍 <b>Найдено: {len(users)}</b>\n\n"
        f"{user_list}\n\n"
        "<i>Отправьте ID нужного пользователя.</i>"
    )
    await message.answer(text, parse_mode="HTML", reply_markup=admin_back_kb())


@admin_router.callback_query(F.data.startswith("admin_u_add_"))
async def admin_user_quick_add_package(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    try:
        user_id = int(callback.data.replace("admin_u_add_", ""))
    except ValueError:
        await callback.answer()
        return

    async with async_session() as session:
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT full_name, phone, pvz_id
                    FROM users
                    WHERE user_id = :uid
                    """
                ),
                {"uid": user_id},
            )
        ).first()

    if not row:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    full_name, phone, pvz_id = row
    if not pvz_id:
        await callback.message.answer(
            "⚠️ У пользователя не указан ПВЗ. Сначала укажите ПВЗ в профиле пользователя.",
            reply_markup=admin_main_kb(),
        )
        await callback.answer()
        return

    await state.set_state(AdminAddPackage.waiting_for_track_number)
    await state.update_data(
        selected_user_id=user_id,
        selected_user_name=full_name or f"ID: {user_id}",
        is_package_add=True,
    )

    await callback.message.answer(
        f"✅ Пользователь выбран: <b>{escape(str(full_name or f'ID: {user_id}'))}</b>\n"
        f"📞 Телефон: {escape(str(phone or 'Не указан'))}\n"
        f"📍 ПВЗ ID: {pvz_id}\n\n"
        "📦 Отправьте трек-номер посылки:",
        parse_mode="HTML",
        reply_markup=admin_add_package_session_kb(),
    )
    await callback.answer()


@admin_router.callback_query(F.data.startswith("admin_u_tr_"))
async def admin_user_quick_tracks(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    try:
        user_id = int(callback.data.replace("admin_u_tr_", ""))
    except ValueError:
        await callback.answer()
        return

    async with async_session() as session:
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT track_number, description, status, created_at
                    FROM packages
                    WHERE user_id = :uid
                    ORDER BY created_at DESC
                    LIMIT 20
                    """
                ),
                {"uid": user_id},
            )
        ).fetchall()

    if not rows:
        await callback.message.answer(
            f"📄 Треки пользователя <code>{user_id}</code> не найдены.",
            parse_mode="HTML",
            reply_markup=admin_main_kb(),
        )
        await callback.answer()
        return

    lines = []
    for i, row in enumerate(rows, 1):
        track, desc, status, created_at = row
        date_str = created_at.strftime("%Y-%m-%d") if created_at else "—"
        lines.append(
            f"<b>{i}.</b> <code>{escape(str(track or '—'))}</code> | "
            f"{escape(str(desc or '—'))} | {escape(str(status or '—'))} | {date_str}"
        )

    text = "📄 <b>Последние треки пользователя</b>\n\n" + "\n".join(lines)
    await callback.message.answer(text, parse_mode="HTML", reply_markup=admin_main_kb())
    await callback.answer()


@admin_router.callback_query(F.data.startswith("admin_u_rf_"))
async def admin_user_quick_referrals(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    try:
        user_id = int(callback.data.replace("admin_u_rf_", ""))
    except ValueError:
        await callback.answer()
        return

    async with async_session() as session:
        rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                        u.user_id,
                        u.full_name,
                        COALESCE(SUM(
                            CASE
                                WHEN UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                                     AND COALESCE(p.weight, 0) > 0
                                THEN ROUND((p.weight * 0.05)::numeric, 2)
                                ELSE 0
                            END
                        ), 0) AS total_bonus,
                        COUNT(p.id) FILTER (
                            WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                        ) AS orders_count
                    FROM users u
                    LEFT JOIN packages p ON p.user_id = u.user_id
                    WHERE u.referral_id = :uid
                    GROUP BY u.user_id, u.full_name
                    ORDER BY total_bonus DESC, u.user_id DESC
                    LIMIT 20
                    """
                ),
                {"uid": user_id},
            )
        ).fetchall()

    if not rows:
        await callback.message.answer(
            f"👥 У пользователя <code>{user_id}</code> пока нет рефералов.",
            parse_mode="HTML",
            reply_markup=admin_main_kb(),
        )
        await callback.answer()
        return

    lines = []
    total_bonus = 0.0
    for i, row in enumerate(rows, 1):
        invited_id, full_name, bonus_sum, orders_count = row
        bonus_val = float(bonus_sum or 0)
        total_bonus += bonus_val
        lines.append(
            f"<b>{i}.</b> {escape(str(full_name or f'ID: {invited_id}'))} "
            f"(ID: <code>{invited_id}</code>) — бонус: <b>{bonus_val:.2f} кг</b>, заказов: {orders_count}"
        )

    text = (
        "👥 <b>Рефералы пользователя</b>\n\n"
        + "\n".join(lines)
        + f"\n\n💰 <b>Итого бонусов: {total_bonus:.2f} кг</b>"
    )
    await callback.message.answer(text, parse_mode="HTML", reply_markup=admin_main_kb())
    await callback.answer()


async def _send_broadcast_preview(message_obj, data: dict):
    segment_label = str(data.get("broadcast_segment_label") or "Все пользователи")
    if data.get("broadcast_type") in {"photo", "video", "document"}:
        media_type = str(data.get("broadcast_type") or "media")
        caption_plain = str(data.get("broadcast_caption_plain") or "")
        preview_text = f"[Медиафайл: {media_type.capitalize()}]\n{caption_plain}".strip()
    else:
        preview_text = str(data.get("broadcast_text_plain") or "")
    preview_text = preview_text[:500] + ("..." if len(preview_text) > 500 else "")

    await message_obj.answer(
        "✅ <b>Подтвердите рассылку</b>\n\n"
        f"<b>Сегмент:</b> {escape(segment_label)}\n\n"
        f"<b>Предпросмотр:</b>\n{escape(preview_text)}",
        reply_markup=admin_broadcast_confirm_kb(),
        parse_mode="HTML",
    )


@admin_router.callback_query(F.data == "admin_bcast_use_last", AdminBroadcast.waiting_for_segment)
async def broadcast_use_last(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    last_data = LAST_BROADCAST_DRAFTS.get(callback.from_user.id)
    if not last_data:
        await callback.answer("Последней рассылки пока нет", show_alert=True)
        return

    await state.update_data(**last_data)
    await state.set_state(AdminBroadcast.waiting_for_confirmation)
    await _send_broadcast_preview(callback.message, last_data)
    await callback.answer("Подставил последнюю рассылку", show_alert=True)


async def broadcast_confirm_internal(message: Message, state: FSMContext):
    """Внутренняя функция для обработки рассылки."""
    # 1. Проверяем, что сообщение содержит контент для рассылки
    data = await state.get_data()
    segment_label = str(data.get("broadcast_segment_label") or "Все пользователи")

    if message.text:
        await state.update_data(
            broadcast_text=message.html_text,
            broadcast_text_plain=message.text,
            broadcast_type=None,
            broadcast_file_id=None,
            broadcast_caption=None,
            broadcast_caption_plain=None,
        )
        text_preview = message.text

    elif message.photo or message.video or message.document:
        # Сохраняем данные для медиа
        media_type = 'photo' if message.photo else ('video' if message.video else 'document')
        file_id = message.photo[-1].file_id if message.photo else (message.video.file_id if message.video else message.document.file_id)
        caption = message.caption_html if message.caption else None

        await state.update_data(
            broadcast_type=media_type,
            broadcast_file_id=file_id,
            broadcast_caption=caption,
            broadcast_caption_plain=message.caption or "",
            broadcast_text=None,
            broadcast_text_plain=None,
        )
        text_preview = f"[Медиафайл: {media_type.capitalize()}]\n" + (message.caption if message.caption else "")

    else:
        await message.answer("⚠️ Вы можете отправить только текст, фото, видео или документ. Попробуйте снова.")
        return

    # 2. Переходим в состояние подтверждения
    await state.set_state(AdminBroadcast.waiting_for_confirmation)

    # 3. Отправляем предпросмотр
    preview_data = await state.get_data()
    preview_data["broadcast_segment_label"] = segment_label
    await _send_broadcast_preview(message, preview_data)

@admin_router.callback_query(F.data == "admin_confirm_broadcast", AdminBroadcast.waiting_for_confirmation)
async def broadcast_execute(callback: CallbackQuery, state: FSMContext, bot: Bot):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    await callback.answer("Начало рассылки...", show_alert=True)
    await callback.message.delete()
    
    data = await state.get_data()
    segment = data.get("broadcast_segment") or "all"
    segment_lang = data.get("broadcast_lang")
    segment_pvz_id = data.get("broadcast_pvz_id")
    segment_label = data.get("broadcast_segment_label") or "Все пользователи"
    
    async with async_session() as session:
        if segment == "language" and segment_lang:
            users_result = await session.execute(
                sql_text(
                    """
                    SELECT user_id
                    FROM users
                    WHERE LOWER(COALESCE(language, 'ru')) = :lang
                    """
                ),
                {"lang": str(segment_lang).lower()},
            )
        elif segment == "inactive":
            users_result = await session.execute(
                sql_text(
                    """
                    SELECT u.user_id
                    FROM users u
                    LEFT JOIN orders o
                      ON o.user_id = u.user_id
                     AND o.created_at >= NOW() - INTERVAL '3 months'
                    WHERE o.user_id IS NULL
                    """
                )
            )
        elif segment == "pvz" and segment_pvz_id is not None:
            users_result = await session.execute(
                sql_text(
                    """
                    SELECT user_id
                    FROM users
                    WHERE pvz_id = :pvz_id
                    """
                ),
                {"pvz_id": int(segment_pvz_id)},
            )
        elif segment == "giveaway":
            # Пользователи у которых ≥1 реферал и которые ещё не участвуют в конкурсе
            users_result = await session.execute(
                sql_text(
                    """
                    SELECT DISTINCT u.user_id
                    FROM users u
                    WHERE (
                        SELECT COUNT(*) FROM users r WHERE r.referral_id = u.user_id
                    ) >= 1
                    AND u.user_id NOT IN (
                        SELECT telegram_id FROM giveaway_participants
                    )
                    """
                )
            )
        elif segment == "giveaway_no_ref":
            # Зарегистрированные пользователи у которых 0 рефералов
            users_result = await session.execute(
                sql_text(
                    """
                    SELECT DISTINCT u.user_id
                    FROM users u
                    WHERE u.full_name IS NOT NULL
                    AND (
                        SELECT COUNT(*) FROM users r WHERE r.referral_id = u.user_id
                    ) = 0
                    """
                )
            )
        else:
            users_result = await session.execute(sql_text("SELECT user_id FROM users"))

        user_ids = [row[0] for row in users_result.all()]
        
    success_count = 0

    # Для конкурсной рассылки — получаем username бота один раз
    is_giveaway_bcast = bool(data.get("broadcast_giveaway_btn"))
    bot_username: str | None = None
    if is_giveaway_bcast:
        import urllib.parse as _urlparse
        bot_info = await bot.get_me()
        bot_username = bot_info.username

    def _make_giveaway_kb(uid: int) -> InlineKeyboardMarkup | None:
        if not is_giveaway_bcast:
            return None
        ref_link = f"https://t.me/{bot_username}?start=ref{uid}"
        share_text = (
            f"🌸 Участвую в розыгрыше бесплатной доставки из Китая!\n"
            f"Drop Logistics разыгрывает 15 кг + 10 кг + 5 кг.\n"
            f"Регистрируйся по моей ссылке 👇\n{ref_link}"
        )
        share_url = (
            "https://t.me/share/url"
            f"?url={_urlparse.quote(ref_link, safe='')}"
            f"&text={_urlparse.quote(share_text, safe='')}"
        )
        return InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="📤 Поделиться", url=share_url),
                InlineKeyboardButton(text="🎉 Участвовать", callback_data="menu_giveaway"),
            ]
        ])

    # 2. Отправляем сообщение
    for user_id in user_ids:
        giveaway_kb = _make_giveaway_kb(user_id)
        sent = False
        if data.get("broadcast_type") in {"photo", "video", "document"}:
            sent = await safe_send_media(
                bot=bot,
                chat_id=user_id,
                media_type=data["broadcast_type"],
                file_id=data["broadcast_file_id"],
                caption=data.get("broadcast_caption"),
                parse_mode="HTML",
                reply_markup=giveaway_kb,
            )
        else:
            sent = await safe_send_message(
                bot=bot,
                chat_id=user_id,
                text=data.get("broadcast_text", ""),
                parse_mode="HTML",
                reply_markup=giveaway_kb,
            )

        if sent:
            success_count += 1

        # Мягкий rate-limit, чтобы не упираться в лимиты Telegram.
        await asyncio.sleep(0.04)

    # 3. Завершение
    await state.clear()
    
    await safe_send_message(
        bot=bot,
        chat_id=callback.from_user.id,
        text=(
            "✅ Рассылка завершена!\n\n"
            f"Сегмент: {segment_label}\n"
            f"Отправлено сообщений: {success_count} из {len(user_ids)}."
        ),
    )
    LAST_BROADCAST_DRAFTS[callback.from_user.id] = {
        "broadcast_segment": segment,
        "broadcast_lang": segment_lang,
        "broadcast_pvz_id": segment_pvz_id,
        "broadcast_segment_label": segment_label,
        "broadcast_type": data.get("broadcast_type"),
        "broadcast_file_id": data.get("broadcast_file_id"),
        "broadcast_caption": data.get("broadcast_caption"),
        "broadcast_caption_plain": data.get("broadcast_caption_plain"),
        "broadcast_text": data.get("broadcast_text"),
        "broadcast_text_plain": data.get("broadcast_text_plain"),
    }
    await callback.message.answer("🔐 <b>Админ-панель</b>\nВыберите действие:", reply_markup=admin_main_kb(), parse_mode="HTML")


@admin_router.callback_query(F.data == "admin_test_broadcast", AdminBroadcast.waiting_for_confirmation)
async def broadcast_test_self(callback: CallbackQuery, state: FSMContext, bot: Bot):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    data = await state.get_data()
    sent = False
    if data.get("broadcast_type") in {"photo", "video", "document"}:
        sent = await safe_send_media(
            bot=bot,
            chat_id=callback.from_user.id,
            media_type=data["broadcast_type"],
            file_id=data["broadcast_file_id"],
            caption=data.get("broadcast_caption"),
            parse_mode="HTML",
        )
    else:
        sent = await safe_send_message(
            bot=bot,
            chat_id=callback.from_user.id,
            text=data.get("broadcast_text", ""),
            parse_mode="HTML",
        )

    if sent:
        await callback.answer("Тест отправлен вам", show_alert=True)
    else:
        await callback.answer("Не удалось отправить тест", show_alert=True)
    
@admin_router.callback_query(F.data == "admin_cancel_broadcast", AdminBroadcast.waiting_for_segment)
@admin_router.callback_query(F.data == "admin_cancel_broadcast", AdminBroadcast.waiting_for_confirmation)
async def broadcast_cancel(callback: CallbackQuery, state: FSMContext):
    """Отмена рассылки из Inline-кнопок."""
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    await state.clear()
    try:
        await callback.message.edit_text("❌ Рассылка отменена.", reply_markup=None)
    except Exception:
        pass
    await callback.message.answer(
        "🔐 <b>Админ-панель</b>\nВыберите действие:",
        reply_markup=admin_main_kb(),
        parse_mode="HTML",
    )
    await callback.answer()

# --------------------------------------------------------------------------------
# ⬅️ Управление навигацией (без изменений)
# --------------------------------------------------------------------------------
# --------------------------------------------------------------------------------
# ➕ Добавление посылки пользователю
# --------------------------------------------------------------------------------
@admin_router.message(F.text == "➕ Добавить посылку")
async def admin_add_package_start(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return

    await state.clear()
    await state.set_state(AdminQuickAdd.scanning)
    await state.update_data(
        qa_track=None,
        qa_category=None,
        qa_await_manual=False,
        qa_session_pins=[],
        qa_last_category=None,
        qa_last_pkg_id=None,
    )

    await message.answer(
        "➕ <b>Быстрое добавление посылок</b>\n\n"
        "📷 Отсканируй посылку — пришли трек одним сообщением.\n"
        "Дальше выберешь <b>категорию</b> и <b>пользователя</b>. И так по кругу.\n\n"
        "Выход — «⬅️ Назад в админ-панель».",
        reply_markup=admin_back_kb(),
        parse_mode="HTML",
    )


# --------------------------------------------------------------------------------
# ⚡ Быстрое добавление: трек → категория → пользователь → по кругу
# --------------------------------------------------------------------------------
@admin_router.message(AdminQuickAdd.scanning)
async def admin_qa_text(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return

    txt = (message.text or "").strip()
    if txt in _QA_CANCEL_TEXTS:
        await state.clear()
        await message.answer("🔐 Админ-панель", reply_markup=admin_main_kb())
        return
    if not txt:
        await message.answer(
            "Пришли трек-номер текстом (отсканируй посылку).",
            reply_markup=admin_back_kb(),
        )
        return

    data = await state.get_data()
    if data.get("qa_await_manual"):
        await _qa_manual_search(message, state, txt)
        return

    await _qa_new_track(message, state, txt)


async def _qa_new_track(message: Message, state: FSMContext, track: str):
    track = track.strip()
    if len(track) < 3:
        await message.answer(
            "❌ Трек слишком короткий (минимум 3 символа). Отсканируй ещё раз.",
            reply_markup=admin_back_kb(),
        )
        return

    async with async_session() as session:
        row = (
            await session.execute(
                sql_text("SELECT id, status, user_id, description FROM packages WHERE track_number = :t"),
                {"t": track},
            )
        ).first()
    data = await state.get_data()
    if row:
        st = (row[1] or "").strip().upper()
        if st != "AWAITING_IU":
            await message.answer(
                f"⚠️ Трек <code>{escape(track)}</code> уже в базе "
                f"(статус: <code>{escape(st or '—')}</code>). Отсканируй следующую.",
                reply_markup=admin_back_kb(),
                parse_mode="HTML",
            )
            return
        await state.update_data(
            qa_track=track,
            qa_category=None,
            qa_await_manual=False,
            qa_promote=True,
            qa_existing_user_id=int(row[2]) if row[2] else None,
            qa_existing_description=(str(row[3]).strip() if row[3] else None) or None,
        )
        existing_name = (str(row[3]).strip() if row[3] else "") or ""
        name_line = (
            f"🏷 Название клиента: <b>{escape(existing_name)}</b>\n"
            "Категория его не заменит.\n\n"
            if existing_name
            else ""
        )
        await message.answer(
            f"📦 Трек: <code>{escape(track)}</code>\n"
            "⏳ Уже в базе как <b>ждём в Китае</b>.\n"
            f"{name_line}"
            "После выбора пользователя статус станет <b>принят в ИУ</b>.\n\n"
            "Категория (необязательно):",
            reply_markup=_qa_category_keyboard(data.get("qa_last_category")),
            parse_mode="HTML",
        )
        return

    await state.update_data(
        qa_track=track,
        qa_category=None,
        qa_await_manual=False,
        qa_promote=False,
        qa_existing_user_id=None,
        qa_existing_description=None,
    )
    await message.answer(
        f"📦 Трек: <code>{escape(track)}</code>\n\nВыбери категорию:",
        reply_markup=_qa_category_keyboard(data.get("qa_last_category")),
        parse_mode="HTML",
    )


@admin_router.callback_query(AdminQuickAdd.scanning, F.data.startswith("qadd_cat_"))
async def admin_qa_category(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return

    data = await state.get_data()
    if not data.get("qa_track"):
        await _safe_callback_answer(callback, "Сначала отсканируй трек", show_alert=True)
        return

    key = callback.data.replace("qadd_cat_", "", 1)
    if key == "skip":
        category = None
        last = data.get("qa_last_category")
    else:
        category = ADMIN_PACKAGE_CATEGORIES.get(key)
        if not category:
            await _safe_callback_answer(callback, "Категория не найдена", show_alert=True)
            return
        last = key

    await state.update_data(qa_category=category, qa_last_category=last)
    await _safe_callback_answer(callback, f"Категория: {category or 'пропущено'}")
    await _qa_show_users(callback.message, state)


async def _qa_show_users(message: Message, state: FSMContext):
    data = await state.get_data()
    pins = data.get("qa_session_pins") or []
    async with async_session() as session:
        users = await get_top_users_for_quick_add(session, pinned_ids=pins, days=30, limit=10)

    if not users:
        await message.answer(
            "Частых пользователей пока нет. Нажми «🔍 Другой пользователь».",
            reply_markup=_qa_user_keyboard([]),
        )
        return

    await message.answer(
        "👤 Выбери пользователя (код — как на фото) или «🔍 Другой»:",
        reply_markup=_qa_user_keyboard(users),
    )


@admin_router.callback_query(AdminQuickAdd.scanning, F.data.startswith("qadd_u_"))
async def admin_qa_pick_user(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    try:
        uid = int(callback.data.replace("qadd_u_", "", 1))
    except ValueError:
        await _safe_callback_answer(callback)
        return
    await _safe_callback_answer(callback)
    await _qa_finalize(callback.message, state, uid)


@admin_router.callback_query(AdminQuickAdd.scanning, F.data == "qadd_manual")
async def admin_qa_manual_prompt(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    data = await state.get_data()
    if not data.get("qa_track"):
        await _safe_callback_answer(callback, "Сначала отсканируй трек", show_alert=True)
        return
    await state.update_data(qa_await_manual=True)
    await _safe_callback_answer(callback)
    await callback.message.answer(
        "🔍 Отправь <b>код</b> / телефон / ID / ФИО пользователя:",
        reply_markup=admin_back_kb(),
        parse_mode="HTML",
    )


async def _qa_manual_search(message: Message, state: FSMContext, term: str):
    async with async_session() as session:
        users = await lookup_users_for_package_add(session, term)

    if not users:
        await message.answer(
            "❌ Не найдено. Отправь другой запрос или вернись «⬅️ Назад в админ-панель».",
            reply_markup=admin_back_kb(),
        )
        return

    if len(users) > 1:
        lines = []
        for i, u in enumerate(users):
            fn = escape(str(u[1] or "Нет ФИО"))
            ph = escape(str(u[2] or "Нет тел."))
            code = escape(str(u[4])) if len(u) > 4 and u[4] else ""
            code_part = f"[{code}] | " if code else ""
            lines.append(f"{i + 1}. {fn} | {ph} | {code_part}ID: <code>{u[0]}</code>")
        await message.answer(
            "🔍 <b>Найдено несколько.</b> Отправь ID нужного:\n\n" + "\n".join(lines),
            reply_markup=admin_back_kb(),
            parse_mode="HTML",
        )
        return  # остаёмся в qa_await_manual: следующий ID снова попадёт сюда

    user = users[0]
    uid = user[0]
    pvz_id = user[3]
    if not pvz_id:
        await message.answer(
            f"⚠️ У пользователя {escape(str(user[1] or f'ID: {uid}'))} не указан ПВЗ.\n"
            "Сначала укажите ПВЗ в профиле пользователя.",
            reply_markup=admin_back_kb(),
            parse_mode="HTML",
        )
        return

    await state.update_data(qa_await_manual=False)
    await _qa_finalize(message, state, uid)


async def _qa_finalize(message: Message, state: FSMContext, user_id: int):
    data = await state.get_data()
    track = data.get("qa_track")
    existing_name = (str(data.get("qa_existing_description") or "").strip()) or None
    # Категория — только если клиент сам ничего не назвал.
    category = None if existing_name else data.get("qa_category")

    if not track:
        await message.answer(
            "❌ Трек потерян. Отсканируй посылку заново.",
            reply_markup=admin_back_kb(),
        )
        return

    if data.get("qa_promote"):
        result = await promote_awaiting_package_to_iu_stock(
            track_number=track,
            user_id=user_id,
            description=category,
        )
    else:
        result = await admin_add_package_to_user(
            user_id=user_id,
            track_number=track,
            description=category,
        )

    if not result["success"]:
        await message.answer(
            f"❌ {escape(str(result['message']))}\n\n"
            "Выбери другого пользователя или отсканируй заново.",
            reply_markup=admin_back_kb(),
            parse_mode="HTML",
        )
        return

    pins = data.get("qa_session_pins") or []
    if user_id not in pins:
        pins = ([user_id] + pins)[:20]

    async with async_session() as session:
        urow = (
            await session.execute(
                sql_text("SELECT full_name, user_code FROM users WHERE user_id = :uid"),
                {"uid": user_id},
            )
        ).first()
    uname = (urow[0] if urow else None) or f"ID {user_id}"
    ucode = (urow[1] if urow else None) or ""

    await state.update_data(
        qa_track=None,
        qa_category=None,
        qa_await_manual=False,
        qa_session_pins=pins,
        qa_last_pkg_id=result["package_id"],
        qa_promote=False,
        qa_existing_user_id=None,
        qa_existing_description=None,
    )

    head = escape(str(ucode)) if ucode else escape(str(uname))
    promoted = bool(data.get("qa_promote"))
    label = existing_name or category
    confirm = (
        f"{'📥' if promoted else '✅'} <b>{head}</b> ← <code>{escape(str(track))}</code>"
        + (f" · {escape(str(label))}" if label else "")
        + (f"\n⏳ → 📦 принят в ИУ" if promoted else "")
        + f"\n👤 {escape(str(uname))} · 📮 id {result['package_id']}"
    )
    undo_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="↩️ Отменить последнее", callback_data=f"qadd_undo_{result['package_id']}")]
        ]
    )
    await message.answer(confirm, reply_markup=undo_kb, parse_mode="HTML")
    await message.answer("📷 Сканируй следующую посылку…", reply_markup=admin_back_kb())


@admin_router.callback_query(F.data.startswith("qadd_undo_"))
async def admin_qa_undo(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    try:
        pid = int(callback.data.replace("qadd_undo_", "", 1))
    except ValueError:
        await _safe_callback_answer(callback)
        return

    res = await admin_delete_package(pid)
    await _safe_callback_answer(callback, res["message"], show_alert=not res["success"])
    try:
        if res["success"]:
            await callback.message.edit_text(
                f"↩️ Отменено: <code>{escape(str(res.get('track') or ''))}</code>",
                parse_mode="HTML",
            )
        else:
            await callback.message.edit_text(
                f"⚠️ {escape(str(res['message']))}",
                parse_mode="HTML",
            )
    except TelegramBadRequest:
        pass


async def admin_add_package_find_user(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    if not message.text:
        return

    # Проверяем, не является ли это кнопкой отмены
    if message.text in ["⬅️ Назад в админ-панель", "❌ Отменить", "❌ Отменить рассылку", "✅ Завершить добавление"]:
        await state.clear()
        await message.answer("🔐 Админ-панель", reply_markup=admin_main_kb())
        return
    
    search_term = message.text.strip()

    async with async_session() as session:
        users = await lookup_users_for_package_add(session, search_term)
    
    if not users:
        await message.answer(
            "❌ Пользователи не найдены. Попробуйте снова.",
            reply_markup=admin_back_kb()
        )
        return
    
    if len(users) > 1:
        lines = []
        for i, u in enumerate(users):
            fn = escape(str(u[1] or "Нет ФИО"))
            ph = escape(str(u[2] or "Нет тел."))
            code = escape(str(u[4])) if len(u) > 4 and u[4] else ""
            code_part = f"[{code}] | " if code else ""
            lines.append(f"{i + 1}. {fn} | {ph} | {code_part}ID: <code>{u[0]}</code>")
        user_list = "\n".join(lines)
        await message.answer(
            f"🔍 <b>Найдено пользователей: {len(users)}</b>\n\n"
            f"{user_list}\n\n"
            "<i>Отправьте ID пользователя для продолжения.</i>",
            reply_markup=admin_back_kb(),
            parse_mode="HTML",
        )
        return
    
    # Найден один пользователь
    user = users[0]
    user_id = user[0]
    pvz_id = user[3]
    
    if not pvz_id:
        await message.answer(
            f"⚠️ У пользователя {escape(str(user[1] or f'ID: {user_id}'))} не указан ПВЗ.\n"
            "Сначала укажите ПВЗ в профиле пользователя.",
            reply_markup=admin_main_kb(),
            parse_mode="HTML",
        )
        await state.clear()
        return

    # Сохраняем user_id в состояние и переходим к вводу трек-номера
    await state.update_data(selected_user_id=user_id, selected_user_name=user[1] or f"ID: {user_id}")
    await state.set_state(AdminAddPackage.waiting_for_track_number)

    user_code_str = (
        f"🏷 Код: <code>{escape(str(user[4]))}</code>\n" if len(user) > 4 and user[4] else ""
    )
    await message.answer(
        "✅ Пользователь найден: "
        f"<b>{escape(str(user[1] or f'ID: {user_id}'))}</b>\n"
        f"📞 Телефон: {escape(str(user[2] or 'Не указан'))}\n"
        f"{user_code_str}"
        f"📍 ПВЗ ID: {pvz_id}\n\n"
        "📦 <b>Отправьте трек-номер посылки:</b>",
        reply_markup=admin_add_package_session_kb(),
        parse_mode="HTML",
    )


@admin_router.message(AdminAddPackage.waiting_for_track_number)
async def admin_add_package_track(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    
    # Проверяем, не является ли это кнопкой отмены
    if message.text in ["⬅️ Назад в админ-панель", "❌ Отменить", "❌ Отменить рассылку", "✅ Завершить добавление"]:
        await state.clear()
        await message.answer("🔐 Админ-панель", reply_markup=admin_main_kb())
        return
    
    track_number = (message.text or "").strip()

    if len(track_number) < 3:
        await message.answer(
            "❌ Трек-номер слишком короткий. Минимум 3 символа.",
            reply_markup=admin_add_package_session_kb()
        )
        return

    # Проверяем, не существует ли уже такой трек-номер
    async with async_session() as session:
        check_query = sql_text("SELECT id FROM packages WHERE track_number = :track")
        check_result = await session.execute(check_query, {"track": track_number})
        existing = check_result.scalar_one_or_none()
        
        if existing:
            await message.answer(
                f"❌ Посылка с трек-номером <code>{escape(track_number)}</code> уже существует.",
                reply_markup=admin_add_package_session_kb(),
                parse_mode="HTML",
            )
            return
    
    # Сохраняем трек-номер и переходим к описанию
    await state.update_data(track_number=track_number)
    await state.set_state(AdminAddPackage.waiting_for_description)
    
    await message.answer(
        "📝 <b>Выберите категорию посылки</b> или отправьте описание текстом:",
        reply_markup=admin_add_package_session_kb(),
        parse_mode="HTML",
    )
    await message.answer(
        "Категории:",
        reply_markup=_admin_package_category_keyboard(),
    )


async def _admin_add_package_finish_core(message: Message, state: FSMContext, description: str | None):
    if description == "—" or description.lower() == "пропустить":
        description = None
    
    data = await state.get_data()
    user_id = data.get("selected_user_id")
    track_number = data.get("track_number")
    user_name = data.get("selected_user_name", f"ID: {user_id}")
    
    if not user_id or not track_number:
        await message.answer(
            "❌ Ошибка: данные не найдены. Начните заново.",
            reply_markup=admin_main_kb()
        )
        await state.clear()
        return
    
    # Добавляем посылку
    result = await admin_add_package_to_user(
        user_id=user_id,
        track_number=track_number,
        description=description
    )
    
    if result["success"]:
        # Используем HTML для безопасного форматирования
        from html import escape
        
        safe_user_name = escape(str(user_name))
        safe_track_number = escape(str(track_number))
        safe_description = escape(str(description or 'Не указано'))
        
        message_text = (
            f"✅ <b>Посылка успешно добавлена!</b>\n\n"
            f"👤 Пользователь: {safe_user_name}\n"
            f"📦 Трек-номер: <code>{safe_track_number}</code>\n"
            f"📝 Описание: {safe_description}\n"
            f"📮 ID посылки: {result['package_id']}\n"
        )
        if result["box_id"]:
            message_text += f"📦 Назначена в бокс ID: {result['box_id']}\n"
        else:
            message_text += "⚠️ Открытый бокс для ПВЗ не найден\n"
        
        message_text += f"\n🔄 Статус: <b>IU_STOCK</b> (Принят в Китае)"

        # Остаемся в сессии пакетного добавления для этого же пользователя.
        await state.update_data(track_number=None)
        await state.set_state(AdminAddPackage.waiting_for_track_number)

        await message.answer(message_text, parse_mode="HTML")
        await message.answer(
            "📦 Отправьте следующий трек-номер для этого пользователя\nили нажмите «✅ Завершить добавление».",
            reply_markup=admin_add_package_session_kb(),
        )
    else:
        # Используем HTML для безопасного форматирования
        from html import escape
        safe_error = escape(str(result['message']))
        await message.answer(
            f"❌ <b>Ошибка при добавлении посылки:</b>\n\n{safe_error}",
            reply_markup=admin_add_package_session_kb(),
            parse_mode="HTML"
        )


@admin_router.message(AdminAddPackage.waiting_for_description)
async def admin_add_package_finish(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    
    # Проверяем, не является ли это кнопкой отмены
    if message.text in ["⬅️ Назад в админ-панель", "❌ Отменить", "❌ Отменить рассылку", "✅ Завершить добавление"]:
        await state.clear()
        await message.answer("🔐 Админ-панель", reply_markup=admin_main_kb())
        return
    
    description = message.text.strip()
    await _admin_add_package_finish_core(message, state, description)


@admin_router.callback_query(AdminAddPackage.waiting_for_description, F.data.startswith("admin_add_pkg_cat_"))
async def admin_add_package_category(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    category_key = callback.data.replace("admin_add_pkg_cat_", "", 1)
    category = ADMIN_PACKAGE_CATEGORIES.get(category_key)
    if not category:
        await _safe_callback_answer(callback, "Категория не найдена", show_alert=True)
        return
    await _safe_callback_answer(callback, f"Категория: {category}")
    await _admin_add_package_finish_core(callback.message, state, category)


@admin_router.message(F.text.in_(["⬅️ Назад в админ-панель", "❌ Отменить", "❌ Отменить рассылку"]))
async def back_to_admin(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    
    await state.clear() 
    await message.answer("🔐 Админ-панель", reply_markup=admin_main_kb())


@admin_router.message(F.text == "⬅️ В меню пользователя")
async def switch_to_user_menu(message: Message, state: FSMContext, bot: Bot): 
    if not _is_admin(message.from_user):
        return
        
    await state.clear()
    
    await show_user_menu(message, state, bot)


# =============================================================================
# 🎉 КОНКУРС (НАВРУЗ) — АДМИН-ПАНЕЛЬ
# =============================================================================

def _giveaway_admin_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 Список участников", callback_data="gadmin_list_0")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="gadmin_stats")],
        [InlineKeyboardButton(text="🏆 Выбрать победителей", callback_data="gadmin_winner")],
        [InlineKeyboardButton(text="⭐️ Топ по рефералам", callback_data="gadmin_top")],
    ])


@admin_router.message(F.text == "🎉 Конкурс (Навруз)")
async def admin_giveaway_main(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    await message.answer(
        "🎉 <b>Управление конкурсом «Навруз»</b>\n\nВыберите действие:",
        parse_mode="HTML",
        reply_markup=_giveaway_admin_kb(),
    )


# ---------------------------------------------------------------------------
# 📊 Статистика конкурса
# ---------------------------------------------------------------------------

@admin_router.callback_query(F.data == "gadmin_stats")
async def gadmin_stats(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    from services.giveaway import calc_tickets

    async with async_session() as session:
        total_participants = (await session.execute(
            sql_text("SELECT COUNT(*) FROM giveaway_participants")
        )).scalar() or 0

        rows = (await session.execute(
            sql_text("""
                SELECT gp.telegram_id,
                       (SELECT COUNT(*) FROM users u WHERE u.referral_id = gp.telegram_id) AS ref_count
                FROM giveaway_participants gp
            """)
        )).fetchall()

    total_tickets = sum(calc_tickets(int(r[1] or 0)) for r in rows)
    participants_with_refs = sum(1 for r in rows if int(r[1] or 0) >= 1)

    text = (
        f"📊 <b>Статистика конкурса «Навруз»</b>\n\n"
        f"👥 Всего участников: <b>{total_participants}</b>\n"
        f"✅ С рефералами (≥1): <b>{participants_with_refs}</b>\n"
        f"🎟 Всего билетов: <b>{total_tickets}</b>\n"
    )
    await callback.answer()
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=_giveaway_admin_kb())
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=_giveaway_admin_kb())


# ---------------------------------------------------------------------------
# 👥 Список участников (постраничный, 10 на страницу)
# ---------------------------------------------------------------------------

@admin_router.callback_query(F.data.startswith("gadmin_list_"))
async def gadmin_list(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    from services.giveaway import calc_tickets

    page = int(callback.data.split("_")[-1])
    per_page = 10

    async with async_session() as session:
        rows = (await session.execute(
            sql_text("""
                SELECT gp.telegram_id, gp.instagram_username, gp.created_at,
                       (SELECT COUNT(*) FROM users u WHERE u.referral_id = gp.telegram_id) AS ref_count
                FROM giveaway_participants gp
                ORDER BY ref_count DESC, gp.created_at ASC
            """)
        )).fetchall()

    total = len(rows)
    chunk = rows[page * per_page : (page + 1) * per_page]

    if not chunk:
        await callback.answer("Участников нет", show_alert=True)
        return

    lines = [f"👥 <b>Участники</b> (стр. {page + 1}/{(total - 1) // per_page + 1}, всего {total}):\n"]
    for i, row in enumerate(chunk, start=page * per_page + 1):
        tid, ig, created_at, ref_count = row
        tickets = calc_tickets(int(ref_count or 0))
        date_str = created_at.strftime("%d.%m") if created_at else "—"
        ig_text = f"@{escape(ig)}" if ig else "не указан"
        lines.append(
            f"{i}. <code>{tid}</code> | {ig_text} | 👥{ref_count} | 🎟{tickets} | {date_str}"
        )

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="◀️ Назад", callback_data=f"gadmin_list_{page - 1}"))
    if (page + 1) * per_page < total:
        nav_buttons.append(InlineKeyboardButton(text="Вперёд ▶️", callback_data=f"gadmin_list_{page + 1}"))

    kb_rows = []
    if nav_buttons:
        kb_rows.append(nav_buttons)
    kb_rows.append([InlineKeyboardButton(text="↩️ К панели конкурса", callback_data="gadmin_back")])
    kb = InlineKeyboardMarkup(inline_keyboard=kb_rows)

    text = "\n".join(lines)
    await callback.answer()
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=kb)


# ---------------------------------------------------------------------------
# ⭐️ Топ по количеству рефералов
# ---------------------------------------------------------------------------

@admin_router.callback_query(F.data == "gadmin_top")
async def gadmin_top(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    from services.giveaway import calc_tickets

    async with async_session() as session:
        rows = (await session.execute(
            sql_text("""
                SELECT gp.telegram_id, gp.instagram_username,
                       (SELECT COUNT(*) FROM users u WHERE u.referral_id = gp.telegram_id) AS ref_count
                FROM giveaway_participants gp
                ORDER BY ref_count DESC
                LIMIT 10
            """)
        )).fetchall()

    if not rows:
        await callback.answer("Участников нет", show_alert=True)
        return

    lines = ["⭐️ <b>Топ-10 по рефералам:</b>\n"]
    medals = ["🥇", "🥈", "🥉"] + ["  "] * 7
    for i, row in enumerate(rows):
        tid, ig, ref_count = row
        tickets = calc_tickets(int(ref_count or 0))
        ig_text = f"@{escape(ig)}" if ig else "не указан"
        lines.append(f"{medals[i]} {ig_text} — 👥 {ref_count} реф. | 🎟 {tickets} билетов")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="↩️ К панели конкурса", callback_data="gadmin_back")]
    ])
    text = "\n".join(lines)
    await callback.answer()
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=kb)


# ---------------------------------------------------------------------------
# 🏆 Выбрать победителей (3 места + бонус топ-реферера)
# ---------------------------------------------------------------------------

@admin_router.callback_query(F.data == "gadmin_winner")
async def gadmin_winner(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return

    from services.giveaway import calc_tickets, TICKET_THRESHOLDS
    import random

    async with async_session() as session:
        rows = (await session.execute(
            sql_text("""
                SELECT gp.telegram_id, gp.instagram_username,
                       (SELECT COUNT(*) FROM users u WHERE u.referral_id = gp.telegram_id) AS ref_count
                FROM giveaway_participants gp
            """)
        )).fetchall()

    if not rows:
        await callback.answer("Нет участников!", show_alert=True)
        return

    # Строим список участников + билеты
    participants = [
        {"tid": row[0], "ig": row[1], "refs": int(row[2] or 0), "tickets": calc_tickets(int(row[2] or 0))}
        for row in rows
    ]

    # Гарантированный бонус: топ по рефералам
    top_ref = max(participants, key=lambda x: x["refs"])

    # В призовых местах участвуют только пользователи с заполненным Instagram.
    # Топ-реферер исключён из призовых мест (ему отдельный гарантированный бонус 5 кг).
    used_ids = {top_ref["tid"]}
    pool = []
    for p in participants:
        ig = (p["ig"] or "").strip()
        if p["tid"] in used_ids:
            continue
        if not ig:
            continue
        if p["tickets"] <= 0:
            continue
        pool.extend([p] * p["tickets"])

    if not pool:
        await callback.answer("Нет участников с Instagram и билетами!", show_alert=True)
        return

    # Честная случайная выборка без приоритетов и без повторений.
    winners = []
    for place in range(1, 4):
        if not pool:
            break
        winner = random.choice(pool)
        winners.append((place, winner))
        used_ids.add(winner["tid"])
        pool = [p for p in pool if p["tid"] not in used_ids]

    prizes = {1: "15 кг", 2: "10 кг", 3: "5 кг"}
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}

    lines = ["🏆 <b>Результаты розыгрыша «Навруз»</b>\n"]
    for place, w in winners:
        ig = w['ig'] or ''
        ig_text = f"@{escape(ig)}" if ig else "не указан"
        lines.append(
            f"{medals[place]} <b>{place} место ({prizes[place]})</b>\n"
            f"   Instagram: {ig_text}\n"
            f"   Telegram ID: <code>{w['tid']}</code>\n"
            f"   Рефералов: {w['refs']} | Билетов: {w['tickets']}\n"
        )

    top_ref_ig_text = f"@{escape(top_ref['ig'])}" if top_ref["ig"] else "не указан"
    lines.append(
        f"\n⭐️ <b>Гарантированный бонус 5 кг</b>\n"
        f"   Instagram: {top_ref_ig_text}\n"
        f"   Telegram ID: <code>{top_ref['tid']}</code>\n"
        f"   Рефералов: {top_ref['refs']}\n"
    )

    lines.append("\nℹ️ <i>Победители выбраны случайно среди участников с заполненным Instagram.</i>")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Разыграть заново", callback_data="gadmin_winner")],
        [InlineKeyboardButton(text="↩️ К панели конкурса", callback_data="gadmin_back")],
    ])
    text = "\n".join(lines)
    await callback.answer()
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=kb)


# ---------------------------------------------------------------------------
# ↩️ Назад к панели конкурса
# ---------------------------------------------------------------------------

@admin_router.callback_query(F.data == "gadmin_back")
async def gadmin_back(callback: CallbackQuery):
    if not _is_admin(callback.from_user):
        await callback.answer()
        return
    await callback.answer()
    try:
        await callback.message.edit_text(
            "🎉 <b>Управление конкурсом «Навруз»</b>\n\nВыберите действие:",
            parse_mode="HTML",
            reply_markup=_giveaway_admin_kb(),
        )
    except Exception:
        await callback.message.answer(
            "🎉 <b>Управление конкурсом «Навруз»</b>\n\nВыберите действие:",
            parse_mode="HTML",
            reply_markup=_giveaway_admin_kb(),
        )