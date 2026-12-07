import os
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from services.translations import translations
from typing import Optional

MINI_APP_URL = (os.getenv("MINI_APP_URL") or "https://app.dropwork.work").rstrip("/")
PRIVACY_URL = (os.getenv("PRIVACY_URL") or "https://www.dropwork.work/privacy").rstrip("/")


def get_open_app_keyboard(lang: str) -> InlineKeyboardMarkup:
    labels = translations.get("open_app_btn") or {}
    text = labels.get(lang) or labels.get("ru") or "📱 Открыть приложение"
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=text, web_app=WebAppInfo(url=MINI_APP_URL)),
    ]])

# -------------------------------------------------------------------------
# ✅ ФУНКЦИЯ КЛАВИАТУРЫ: ГЛАВНОЕ МЕНЮ 
# -------------------------------------------------------------------------

def get_main_menu_inline_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура главного меню (Inline).
    """
    # Предполагается, что 'menu_buttons' содержит список текстов
    buttons = translations["menu_buttons"][lang] 
    
    services_text = translations["messages"][lang].get("services_menu_button", "🧩 Доп. услуги")
    giveaway_text = translations["messages"][lang].get("giveaway_menu_button", "🎉 Конкурс")
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        # 4 КРУПНЫЕ КНОПКИ
        [InlineKeyboardButton(text=buttons[3], callback_data="menu_prohibited")],
        [InlineKeyboardButton(text=buttons[2], callback_data="menu_referral")],
        [InlineKeyboardButton(text=buttons[1], callback_data="menu_orders")],

        # Конкурс (одна кнопка, содержимое раздела внутри)
        [InlineKeyboardButton(text=giveaway_text, callback_data="menu_giveaway")],

        # 2 РЯДА ПАРНЫХ КНОПОК
        [
            InlineKeyboardButton(text=buttons[5], callback_data="menu_support"),
            InlineKeyboardButton(text=services_text, callback_data="menu_services"),
        ],
        [
            InlineKeyboardButton(text=buttons[6], callback_data="menu_settings"),
            InlineKeyboardButton(text=buttons[7], callback_data="menu_profile"),
        ],
        [
            InlineKeyboardButton(text=buttons[4], callback_data="menu_about_us"),
        ]
    ])
    return keyboard

# -------------------------------------------------------------------------
# 🆕 НОВАЯ КЛАВИАТУРА: МЕНЮ ДЛЯ ПОСЫЛОК (до 100 кг)
# -------------------------------------------------------------------------

def get_small_cargo_menu(lang: str) -> InlineKeyboardMarkup:
    """
    Меню для пользователей, отправляющих посылки до 100 кг.
    callback_data уникальны и НЕ конфликтуют с остальными.
    """
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="📮 Отправить посылку",
                callback_data="small_send"
            )
        ],
        [
            InlineKeyboardButton(
                text="💵 Тарифы",
                callback_data="small_prices"
            ),
            InlineKeyboardButton(
                text="📍 Мой ПВЗ",
                callback_data="small_pvz"
            )
        ],
        [
            InlineKeyboardButton(
                text="💬 Поддержка",
                callback_data="small_support"
            )
        ]
    ])
    return keyboard

# -------------------------------------------------------------------------
# 🆕 НОВАЯ ФУНКЦИЯ КЛАВИАТУРЫ: ТОЛЬКО КНОПКА "МЕНЮ" ДЛЯ ИНФО-РАЗДЕЛОВ
# (Использует callback_data="menu")
# -------------------------------------------------------------------------

def get_menu_only_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура с одной кнопкой "🏠 Меню" (callback_data="menu").
    """
    menu_text = translations["buttons"][lang]["menu"]
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=menu_text, callback_data="menu")
        ]
    ])
    return keyboard


def get_support_keyboard(lang: str, in_faq: bool = False) -> InlineKeyboardMarkup:
    """
    Клавиатура раздела поддержки:
    - обычный экран: FAQ + Меню
    - экран FAQ: Назад в поддержку + Меню
    """
    msg = translations["messages"][lang]
    buttons = translations["buttons"][lang]
    menu_text = buttons.get("menu", "🏠 Меню")

    if in_faq:
        back_text = msg.get("support_back_button", "⬅️ Назад в поддержку")
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=back_text, callback_data="menu_support")],
                [InlineKeyboardButton(text=menu_text, callback_data="menu")],
            ]
        )

    faq_text = msg.get("support_faq_button", "❓ FAQ")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=faq_text, callback_data="menu_support_faq")],
            [InlineKeyboardButton(text=menu_text, callback_data="menu")],
        ]
    )


def get_services_menu_keyboard(lang: str, catalog: list[dict]) -> InlineKeyboardMarkup:
    msg = translations["messages"][lang]
    buttons = [
        [InlineKeyboardButton(text=msg.get("services_rates_button", "💵 Тарифы услуг"), callback_data="menu_services_rates")]
    ]
    buttons.extend([[InlineKeyboardButton(text=item["title"], callback_data=f"service_pick_{item['key']}")] for item in catalog])
    buttons.append([InlineKeyboardButton(text=msg.get("services_back_button", "⬅️ Назад"), callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_services_cancel_keyboard(lang: str) -> InlineKeyboardMarkup:
    msg = translations["messages"][lang]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=msg.get("services_cancel_button", "❌ Отменить"), callback_data="menu_services")],
        ]
    )


def get_services_rates_keyboard(lang: str) -> InlineKeyboardMarkup:
    msg = translations["messages"][lang]
    menu_text = translations["buttons"][lang].get("menu", "🏠 Меню")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=msg.get("services_back_to_list_button", "⬅️ К списку услуг"), callback_data="menu_services")],
            [InlineKeyboardButton(text=menu_text, callback_data="menu")],
        ]
    )


def get_onboarding_quick_keyboard(lang: str) -> InlineKeyboardMarkup:
    """
    Онбординг: показывается вместо меню при первом входе.
    Каждая кнопка открывает раздел и помечает онбординг просмотренным.
    """
    msg = translations["messages"][lang]
    done_labels = {"ru": "✅ Всё понятно", "tj": "✅ Фаҳмидам", "uz": "✅ Tushundim"}
    done_text = done_labels.get(lang, "✅ Всё понятно")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=msg.get("onboarding_tracks_button", "📄 Мои посылки"), callback_data="onboarding_menu_tracks")],
            [InlineKeyboardButton(text=msg.get("onboarding_support_button", "💬 Поддержка"), callback_data="onboarding_menu_support")],
            [InlineKeyboardButton(text=done_text, callback_data="onboarding_done")],
        ]
    )


def get_referral_keyboard(lang: str) -> InlineKeyboardMarkup:
    """
    Клавиатура для реферальной программы с кнопкой "Мои рефералы".
    """
    buttons = translations["buttons"][lang]
    menu_text = buttons["menu"]
    my_referrals_text = translations["messages"][lang].get("my_referrals_button", "👥 Мои рефералы")
    bonus_history_text = translations["messages"][lang].get("bonus_history_button", "📜 История бонусов")
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=my_referrals_text, callback_data="my_referrals")
        ],
        [
            InlineKeyboardButton(text=bonus_history_text, callback_data="bonus_history")
        ],
        [
            InlineKeyboardButton(text=menu_text, callback_data="menu")
        ]
    ])
    return keyboard


# -------------------------------------------------------------------------
# ✅ ФУНКЦИЯ КЛАВИАТУРЫ: ВЫБОР ЯЗЫКА
# -------------------------------------------------------------------------

def get_language_inline_keyboard(lang: str = "ru") -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура для выбора языка (Inline). Можно сразу открыть Mini App.
    """
    labels = translations.get("open_app_btn") or {}
    app_text = labels.get(lang) or labels.get("ru") or "📱 Открыть приложение"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang_ru"),
        ],
        [
            InlineKeyboardButton(text="🇹🇯 Тоҷикӣ", callback_data="lang_tj"),
        ],
        [
            InlineKeyboardButton(text="🇺🇿 Ўзбекча", callback_data="lang_uz"),
        ],
        [
            InlineKeyboardButton(text=app_text, web_app=WebAppInfo(url=MINI_APP_URL)),
        ],
    ])
    return keyboard

# -------------------------------------------------------------------------
# ✅ ФУНКЦИЯ КЛАВИАТУРЫ: ВЫБОР МАРШРУТА
# -------------------------------------------------------------------------

def get_routes_inline_keyboard(lang: str, is_from_step: bool = True) -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура для выбора маршрута отправления/назначения.
    """
    if is_from_step:
        buttons = translations["routes_from"][lang]
    else:
        buttons = translations["routes_to"][lang]
        
    back_text = translations["buttons"][lang]["back"]
    menu_text = translations["buttons"][lang]["menu"]

    inline_keyboard = []
    callback_prefix = "route_from_" if is_from_step else "route_to_"
    
    # Создаем плиточную раскладку 2x2
    for i in range(0, len(buttons), 2):
        row = []
        for j in range(2):
            idx = i + j
            if idx < len(buttons):
                # В качестве callback_data используем индекс кнопки (0, 1, 2...)
                row.append(InlineKeyboardButton(text=buttons[idx], callback_data=f"{callback_prefix}{idx}"))
        if row:
            inline_keyboard.append(row)
            
    # Добавляем кнопку навигации в отдельный ряд
    if is_from_step:
        # Если это шаг "Откуда", то только "Меню"
        inline_keyboard.append([InlineKeyboardButton(text=menu_text, callback_data="go_to_menu")])
    else:
        # Если это шаг "Куда", то "Назад" (к шагу "Откуда") и "Меню"
        inline_keyboard.append([
            InlineKeyboardButton(text=back_text, callback_data="calc_back_to_from"),
            InlineKeyboardButton(text=menu_text, callback_data="go_to_menu")
        ])

    return InlineKeyboardMarkup(inline_keyboard=inline_keyboard)

# -------------------------------------------------------------------------
# ✅ ФУНКЦИЯ КЛАВИАТУРЫ: НАЗАД + МЕНЮ (для шагов ввода чисел)
# -------------------------------------------------------------------------
# ИСПОЛЬЗУЕТСЯ НА ШАГАХ ВВОДА ДЛИНЫ, ШИРИНЫ, ВЫСОТЫ, ВЕСА И КОЛИЧЕСТВА
def get_back_and_menu_inline_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура с кнопками "⬅️ Назад" (возврат к предыдущему параметру) и "🏠 Меню".
    """
    back_text = translations["buttons"][lang]["back"]
    menu_text = translations["buttons"][lang]["menu"]
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            # calc_back_step должен обрабатываться как шаг назад в FSM
            InlineKeyboardButton(text=back_text, callback_data="calc_back_step"), 
            InlineKeyboardButton(text=menu_text, callback_data="go_to_menu")
        ]
    ])
    return keyboard


# -------------------------------------------------------------------------
# ⏪ ВОССТАНОВЛЕННОЕ ИМЯ: get_menu_inline_keyboard (РАБОТАЕТ С go_to_menu)
# -------------------------------------------------------------------------

def get_menu_inline_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура с кнопкой "Меню" (используется как общая кнопка навигации с callback_data="go_to_menu").
    """
    menu_text = translations["buttons"][lang]["menu"]
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=menu_text, callback_data="go_to_menu")
        ]
    ])
    return keyboard

# -------------------------------------------------------------------------
# ✅ ФУНКЦИЯ КЛАВИАТУРЫ: ПРОФИЛЬ (с кнопкой "Назад")
# -------------------------------------------------------------------------

def get_profile_inline_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура профиля: настройки + назад.
    """
    back_text = translations["buttons"][lang]["back"]
    settings_text = translations["messages"][lang].get("profile_go_settings", "⚙️ Настройки")

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=settings_text, callback_data="menu_settings")
        ],
        [
            InlineKeyboardButton(text=back_text, callback_data="menu")
        ]
    ])
    return keyboard




# -------------------------------------------------------------------------
# ✅ ФУНКЦИЯ КЛАВИАТУРЫ: ПОДТВЕРЖДЕНИЕ ГАБАРИТОВ
# -------------------------------------------------------------------------

def get_confirm_dimensions_inline_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Создает клавиатуру с выбором: подтвердить габариты, изменить их, вернуться или меню.
    """
    try:
        buttons_texts = translations["buttons"][lang]
        confirm_text = buttons_texts["confirm_dimensions"]
        edit_text = buttons_texts["edit_dimensions"] 
        back_text = buttons_texts["back"]
        menu_text = buttons_texts["menu"]
    except (KeyError, TypeError):
        confirm_text = "✅ Подтвердить габариты"
        edit_text = "✏️ Изменить габариты"
        back_text = "⬅️ Назад"
        menu_text = "🏠 Меню"
        
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            # 1. Подтвердить
            InlineKeyboardButton(text=confirm_text, callback_data="confirm_dims"),
        ],
        [
            # 2. Изменить
            InlineKeyboardButton(text=edit_text, callback_data="edit_dims"),
        ],
        [
            # 3. Назад (возврат к вводу количества)
            InlineKeyboardButton(text=back_text, callback_data="calc_back_to_quantity"), 
            # 4. Меню
            InlineKeyboardButton(text=menu_text, callback_data="go_to_menu"),
        ]
    ])
    return keyboard

# -------------------------------------------------------------------------
# ❌ УДАЛЕНО: ФУНКЦИЯ КЛАВИАТУРЫ: ПРОПУСК КОММЕНТАРИЯ
# -------------------------------------------------------------------------
# def get_comment_skip_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
#     """
#     Создает клавиатуру с кнопкой '➡️ Пропустить' для шага ввода комментария.
#     """
#     # ... (Удалено по запросу пользователя)
#     pass


# -------------------------------------------------------------------------
# ✅ ФУНКЦИЯ КЛАВИАТУРЫ: ВЫБОР СПИСАНИЯ БОНУСОВ
# -------------------------------------------------------------------------

def get_bonus_debit_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Создает клавиатуру с выбором: списать бонусы или продолжить без списания.
    """
    try:
        buttons_texts = translations["buttons"][lang]
        debit_text = buttons_texts["debit_bonus"]
        skip_text = buttons_texts["skip_debit"]
    except (KeyError, TypeError):
        debit_text = "🎁 Списать бонусные кг"
        skip_text = "➡️ Продолжить без списания"


    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=debit_text, callback_data="debit_bonus")
        ],
        [
            InlineKeyboardButton(text=skip_text, callback_data="skip_debit")
        ]
    ])
    return keyboard

# -------------------------------------------------------------------------
# 🆕 НОВАЯ ФУНКЦИЯ КЛАВИАТУРЫ: ФИНАЛЬНОЕ ПОДТВЕРЖДЕНИЕ + МЕНЕДЖЕР
# -------------------------------------------------------------------------

def get_confirm_order_keyboard_with_manager(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура для финального подтверждения/отмены заказа, включая кнопку связи с менеджером.
    Порядок: Подтвердить, Менеджер, Отменить.
    """
    try:
        buttons_texts = translations["buttons"][lang]
        confirm_text = buttons_texts["confirm_final_inline"]
        manager_text = buttons_texts["contact_manager"]
        cancel_text = buttons_texts["cancel_order"]
    except (KeyError, TypeError):
        confirm_text = "✅ Подтвердить заказ"
        manager_text = "📞 Связаться с менеджером"
        cancel_text = "❌ Отменить заказ"

    confirm_button = InlineKeyboardButton(text=confirm_text, callback_data="confirm_final_order")
    manager_button = InlineKeyboardButton(text=manager_text, url="https://t.me/cargo365plus_support")
    cancel_button = InlineKeyboardButton(text=cancel_text, callback_data="cancel_order")
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [confirm_button],  # 1. Подтвердить
        [manager_button],  # 2. Связаться с менеджером
        [cancel_button]    # 3. Отменить заказ
    ])
    return keyboard

# -------------------------------------------------------------------------
# ✅ ФУНКЦИЯ КЛАВИАТУРЫ: ФИНАЛЬНОЕ ПОДТВЕРЖДЕНИЕ ПОСЛЕ РАСЧЕТА (СТАРАЯ ВЕРСИЯ - ОСТАВЛЕНА ДЛЯ СОВМЕСТИМОСТИ)
# -------------------------------------------------------------------------

def get_confirm_order_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура для финального подтверждения/отмены заказа после всех расчетов.
    (Старая версия, которую заменит get_confirm_order_keyboard_with_manager)
    """
    try:
        buttons_texts = translations["buttons"][lang]
        confirm_text = buttons_texts["confirm_final_inline"]
        cancel_text = buttons_texts["cancel_order"]
    except (KeyError, TypeError):
        confirm_text = "✅ Подтвердить заказ"
        cancel_text = "❌ Отменить заказ"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=confirm_text, callback_data="confirm_final_order")
        ],
        [
            InlineKeyboardButton(text=cancel_text, callback_data="cancel_order")
        ]
    ])
    return keyboard
    
# -------------------------------------------------------------------------
# ✅ ФУНКЦИЯ КЛАВИАТУРЫ: ПОДТВЕРЖДЕНИЕ РЕГИСТРАЦИИ (confirm_reg)
# -------------------------------------------------------------------------

def get_confirm_registration_inline_keyboard(lang: str) -> Optional[InlineKeyboardMarkup]:
    """
    Клавиатура для финального подтверждения/отмены данных регистрации.
    """
    try:
        buttons_texts = translations["buttons"][lang]
        confirm_text = buttons_texts["confirm_data"] # "Подтвердить данные"
        restart_text = buttons_texts["restart_registration"]
        privacy_text = translations["messages"][lang].get(
            "privacy_btn", "Политика конфиденциальности"
        )
    except (KeyError, TypeError):
        confirm_text = "✅ Подтвердить данные"
        restart_text = "🔄 Изменить данные"
        privacy_text = "Политика конфиденциальности"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=confirm_text, callback_data="confirm_reg")
        ],
        [
            InlineKeyboardButton(text=restart_text, callback_data="restart_reg")
        ],
        [
            InlineKeyboardButton(text=privacy_text, url=PRIVACY_URL)
        ]
    ])
    return keyboard


def get_pvz_choose_keyboard(lang: str):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="1️⃣ 19-й микрорайон",
                callback_data="pvz_19"
            )
        ],
        [
            InlineKeyboardButton(
                text="2️⃣ Спитаменский район",
                callback_data="pvz_spitamen"
            )
        ]
    ])
    return keyboard

# -------------------------------------------------------------------------
# 📦 КЛАВИАТУРЫ ДЛЯ РАЗДЕЛА "МОИ ТРЕК-НОМЕРА"
# -------------------------------------------------------------------------

def get_tracks_menu_keyboard(lang: str = "ru") -> InlineKeyboardMarkup:
    """
    Меню треков: 4 кнопки — добавить, посылки, история, меню.
    Редкие действия (поиск, поддержка, переименование, смена трека) доступны
    внутри карточки конкретного трека.
    """
    buttons = translations["buttons"][lang]
    msg = translations["messages"][lang]
    menu_text = buttons["menu"]
    add_track_text = buttons.get("add_track", "➕ Добавить трек")

    parcels_labels = {"ru": "📋 Мои посылки", "tj": "📋 Бастаҳои ман", "uz": "📋 Mening pochtalari"}
    history_labels = {"ru": "📜 История", "tj": "📜 Таърих", "uz": "📜 Tarix"}

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=add_track_text, callback_data="add_track")],
        [InlineKeyboardButton(
            text=parcels_labels.get(lang, "📋 Мои посылки"),
            callback_data="list_tracks_all_p0",
        )],
        [InlineKeyboardButton(
            text=history_labels.get(lang, "📜 История"),
            callback_data="tracks_history_p0",
        )],
        [InlineKeyboardButton(text=menu_text, callback_data="menu")],
    ])


def get_tracks_pagination_keyboard(
    lang: str,
    page: int,
    total_pages: int,
    prefix: str,
    active_filter: str | None = None,
) -> InlineKeyboardMarkup:
    """Кнопки пагинации для списка треков или истории (Назад / Далее / В меню треков)."""
    msg = translations["messages"][lang]
    buttons = translations["buttons"][lang]
    kb = []

    if active_filter is not None:
        kb.append(
            [
                InlineKeyboardButton(
                    text=("✅ " if active_filter == "all" else "") + msg.get("tracks_filter_all", "Все"),
                    callback_data="list_tracks_all_p0",
                ),
                InlineKeyboardButton(
                    text=("✅ " if active_filter == "transit" else "") + msg.get("tracks_filter_transit", "В пути"),
                    callback_data="list_tracks_transit_p0",
                ),
            ]
        )
        kb.append(
            [
                InlineKeyboardButton(
                    text=("✅ " if active_filter == "stock" else "") + msg.get("tracks_filter_stock", "На складе"),
                    callback_data="list_tracks_stock_p0",
                ),
                InlineKeyboardButton(
                    text=("✅ " if active_filter == "ready" else "") + msg.get("tracks_filter_ready", "Готово"),
                    callback_data="list_tracks_ready_p0",
                ),
            ]
        )
        kb.append(
            [
                InlineKeyboardButton(
                    text=("✅ " if active_filter == "problem" else "") + msg.get("tracks_filter_problem", "Проблемные"),
                    callback_data="list_tracks_problem_p0",
                )
            ]
        )

    row = []
    if page > 0:
        row.append(InlineKeyboardButton(
            text=msg.get("prev_page", "⬅️ Назад"),
            callback_data=f"{prefix}_p{page - 1}"
        ))
    if total_pages > 1 and page < total_pages - 1:
        row.append(InlineKeyboardButton(
            text=msg.get("next_page", "➡️ Далее"),
            callback_data=f"{prefix}_p{page + 1}"
        ))
    if row:
        kb.append(row)

    # Действия с треками — в одну строку
    rename_labels = {"ru": "🏷 Переименовать", "tj": "🏷 Номгузорӣ", "uz": "🏷 Nomlash"}
    changed_labels = {"ru": "🔄 Трек поменялся", "tj": "🔄 Трек иваз шуд", "uz": "🔄 Trek o'zgardi"}
    delete_labels = {"ru": "🗑 Удалить трек", "tj": "🗑 Трек ҳазф", "uz": "🗑 Trekni o'chirish"}
    kb.append([
        InlineKeyboardButton(
            text=rename_labels.get(lang, "🏷 Переименовать"),
            callback_data="label_track_choose",
        ),
        InlineKeyboardButton(
            text=changed_labels.get(lang, "🔄 Трек поменялся"),
            callback_data="edit_track",
        ),
    ])
    kb.append([
        InlineKeyboardButton(
            text=delete_labels.get(lang, "🗑 Удалить трек"),
            callback_data="delete_track",
        ),
    ])
    kb.append(
        [
            InlineKeyboardButton(
                text=msg.get("support_track_button", "📩 Поддержка по треку"),
                callback_data="support_track_choose",
            )
        ]
    )
    kb.append([InlineKeyboardButton(text=buttons.get("back", "⬅️ Назад"), callback_data="menu_tracks")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def get_tracks_history_keyboard(
    lang: str,
    page: int,
    total_pages: int,
    prefix: str,
    active_filter: str = "all",
) -> InlineKeyboardMarkup:
    """Клавиатура истории: фильтры периода + пагинация + назад."""
    msg = translations["messages"][lang]
    buttons = translations["buttons"][lang]

    filter_row = [
        InlineKeyboardButton(
            text=("✅ " if active_filter == "1m" else "") + msg.get("history_filter_1m", "1 месяц"),
            callback_data="tracks_history_1m_p0",
        ),
        InlineKeyboardButton(
            text=("✅ " if active_filter == "3m" else "") + msg.get("history_filter_3m", "3 месяца"),
            callback_data="tracks_history_3m_p0",
        ),
        InlineKeyboardButton(
            text=("✅ " if active_filter == "1y" else "") + msg.get("history_filter_1y", "1 год"),
            callback_data="tracks_history_1y_p0",
        ),
    ]

    row = []
    if page > 0:
        row.append(
            InlineKeyboardButton(
                text=msg.get("prev_page", "⬅️ Назад"),
                callback_data=f"{prefix}_p{page - 1}",
            )
        )
    if total_pages > 1 and page < total_pages - 1:
        row.append(
            InlineKeyboardButton(
                text=msg.get("next_page", "➡️ Далее"),
                callback_data=f"{prefix}_p{page + 1}",
            )
        )

    rename_labels = {"ru": "🏷 Переименовать", "tj": "🏷 Номгузорӣ", "uz": "🏷 Nomlash"}

    kb = [filter_row]
    if row:
        kb.append(row)
    kb.append([
        InlineKeyboardButton(
            text=rename_labels.get(lang, "🏷 Переименовать"),
            callback_data="label_track_choose",
        ),
    ])
    kb.append(
        [
            InlineKeyboardButton(
                text=msg.get("support_track_button", "📩 Поддержка по треку"),
                callback_data="support_track_choose",
            )
        ]
    )
    kb.append([InlineKeyboardButton(text=buttons.get("back", "⬅️ Назад"), callback_data="menu_tracks")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def get_skip_description_keyboard(lang: str) -> InlineKeyboardMarkup:
    """
    Кнопка пропуска описания. Полностью совместима с tracks.py.
    Текст берется из словаря переводов.
    """
    try:
        # Используем .get() с безопасным значением по умолчанию, чтобы избежать KeyError
        button_text = translations["buttons"][lang].get("skip_description", "➡️ Пропустить")
    except (KeyError, TypeError):
        # Если не найден даже словарь "buttons" для языка, используем русский дефолт
        button_text = "➡️ Пропустить"
        
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=button_text, callback_data="skip_description")]
    ])
    return keyboard


def get_description_categories_keyboard(lang: str) -> InlineKeyboardMarkup:
    """
    Популярные категории для описания посылки:
    - список в 2 колонки,
    - кнопка "Другое" для ручного ввода.
    """
    msg = translations["messages"][lang]
    rows = [
        [
            InlineKeyboardButton(text=msg.get("desc_cat_electronics", "📱 Электроника"), callback_data="desc_cat_electronics"),
            InlineKeyboardButton(text=msg.get("desc_cat_phone_case", "📱 Чехлы"), callback_data="desc_cat_phone_case"),
        ],
        [
            InlineKeyboardButton(text=msg.get("desc_cat_clothes", "👕 Одежда"), callback_data="desc_cat_clothes"),
            InlineKeyboardButton(text=msg.get("desc_cat_shoes", "👟 Обувь"), callback_data="desc_cat_shoes"),
        ],
        [
            InlineKeyboardButton(text=msg.get("desc_cat_kids_clothes", "🧸 Детская одежда"), callback_data="desc_cat_kids_clothes"),
            InlineKeyboardButton(text=msg.get("desc_cat_accessories", "💍 Аксессуары"), callback_data="desc_cat_accessories"),
        ],
        [
            InlineKeyboardButton(text=msg.get("desc_cat_cosmetics", "💄 Косметика"), callback_data="desc_cat_cosmetics"),
            InlineKeyboardButton(text=msg.get("desc_cat_home", "🏠 Товары для дома"), callback_data="desc_cat_home"),
        ],
        [
            InlineKeyboardButton(text=msg.get("desc_cat_other", "✍️ Другое (написать)"), callback_data="desc_cat_other"),
        ],
    ]
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=rows
    )
    return keyboard


def get_edit_track_keyboard(lang: str, track_id: str) -> InlineKeyboardMarkup:
    """
    Кнопки управления конкретным треком.
    Полностью совместимо с tracks.py
    """
    buttons = translations["buttons"][lang]
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=translations["messages"][lang].get("edit_track_button", "✏️ Изменить трек"), 
            callback_data=f"edit_track_{track_id}"
        )],
        [InlineKeyboardButton(
            text=translations["messages"][lang].get("delete_track_button", "🗑 Удалить"), 
            callback_data=f"delete_track_{track_id}"
        )],
        [InlineKeyboardButton(text=buttons["back"], callback_data="menu_tracks")]
    ])
    return keyboard


def get_parcel_menu_keyboard(lang: str) -> InlineKeyboardMarkup:
    """
    Главное меню — 3 логических блока:
    1. Главные действия (доставка, треки, бонусы)
    2. Конкурс (если активен — добавляется снаружи через _inject_giveaway_into_menu)
    3. Сервисы (поддержка, доп. услуги, настройки, профиль)
    4. Справка (о нас, запрещённые товары, отзывы)
    """
    buttons = translations["buttons"][lang]
    menu_btns = translations["menu_buttons"][lang]
    services_text = translations["messages"][lang].get("services_menu_button", "🧩 Доп. услуги")
    giveaway_text = translations["messages"][lang].get("giveaway_menu_button", "🎉 Конкурс")

    webapp_text = {
        "ru": "📱 Открыть приложение",
        "tj": "📱 Кушодани барнома",
        "uz": "📱 Ilovani ochish",
    }.get(lang, "📱 Открыть приложение")

    return InlineKeyboardMarkup(inline_keyboard=[
        # ── Блок 1: Главные действия ──────────────────────
        [InlineKeyboardButton(
            text=buttons["parcel_create"],       # 📦 Оформить доставку
            callback_data="parcel_create",
        )],
        [
            InlineKeyboardButton(
                text=buttons["menu_tracks"],     # 📄 Мои посылки
                callback_data="menu_tracks",
            ),
            InlineKeyboardButton(
                text=menu_btns[2],               # 🎁 Бонусы
                callback_data="menu_referral",
            ),
        ],

        # ── Блок 2: Конкурс ───────────────────────────────
        [InlineKeyboardButton(
            text=giveaway_text,                  # 🎉 Конкурс
            callback_data="menu_giveaway",
        )],

        # ── Блок 3: Сервисы ───────────────────────────────
        [
            InlineKeyboardButton(
                text=menu_btns[5],               # 💬 Поддержка
                callback_data="menu_support",
            ),
            InlineKeyboardButton(
                text=services_text,              # 🧩 Доп. услуги
                callback_data="menu_services",
            ),
        ],
        [
            InlineKeyboardButton(
                text=menu_btns[6],               # ⚙️ Настройки
                callback_data="menu_settings",
            ),
            InlineKeyboardButton(
                text=menu_btns[7],               # 👤 Профиль
                callback_data="menu_profile",
            ),
        ],

        # ── Блок 4: Справка ───────────────────────────────
        [
            InlineKeyboardButton(
                text=menu_btns[4],               # ℹ️ О нас
                callback_data="menu_about_us",
            ),
            InlineKeyboardButton(
                text=menu_btns[3],               # 🚫 Запрещённые товары
                callback_data="menu_prohibited",
            ),
            InlineKeyboardButton(
                text=buttons["menu_reviews"],    # ⭐ Отзывы
                callback_data="menu_reviews",
            ),
        ],

        # ── Mini App ──────────────────────────────────────
        [InlineKeyboardButton(
            text=webapp_text,
            web_app=WebAppInfo(url=MINI_APP_URL),
        )],
    ])

# -------------------------------------------------------------------------
# 📦 КЛАВИАТУРА: ВЫБОР МАРКЕТПЛЕЙСА (для раздела "Оформить доставку")
# -------------------------------------------------------------------------

def get_marketplace_keyboard(lang: str) -> InlineKeyboardMarkup:
    """
    Клавиатура выбора маркетплейса.
    """
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛒 Pinduoduo", callback_data="mp_pinduoduo")],
        [InlineKeyboardButton(text="🛍 1688", callback_data="mp_1688")],
        [InlineKeyboardButton(text="🛍 Taobao", callback_data="mp_taobao")],
        [InlineKeyboardButton(text="👟 Poizon", callback_data="mp_poizon")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")]
    ])
    return keyboard

def get_parcel_settings_keyboard(lang: str) -> InlineKeyboardMarkup:
    """Клавиатура для меню настроек посылок (до 100 кг)."""
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=translations["settings"][lang]["change_fio"], 
                callback_data="change_fio_start"
            )
        ],
        [
            InlineKeyboardButton(
                text=translations["settings"][lang]["change_phone"], 
                callback_data="change_phone_start"
            )
        ],
        [
            InlineKeyboardButton(
                text=translations["settings"][lang]["change_pvz"], 
                callback_data="change_pvz_start"
            )
        ],
        # Смена языка
        [
            InlineKeyboardButton(
                text=translations["buttons"][lang]["menu_lang"], # Текст "🌐 Сменить язык"
                callback_data="menu_change_lang" # Callback для открытия меню выбора языка
            )
        ],
        # ⬅️ ИЗМЕНЕНА КНОПКА НАЗАД (для логической группировки)
        [
            InlineKeyboardButton(
                text=translations["buttons"][lang]["back_to_menu"],
                callback_data="menu"
            )
        ]
    ])
    return keyboard


# -------------------------------------------------------------------------
# 💻 КЛАВИАТУРА: ВЫБОР ОПЕРАЦИОННОЙ СИСТЕМЫ (НОВЫЙ ФРАГМЕНТ)
# -------------------------------------------------------------------------

def get_os_selection_keyboard(mp_code: str, lang: str) -> InlineKeyboardMarkup:
    """
    Клавиатура для выбора ОС после выбора маркетплейса.
    """
    # Предполагаем, что у вас есть ключ 'back_to_mp_selection' или используем 'back_to_menu'
    back_button_text = translations["buttons"][lang].get("back_to_mp_selection", "⬅️ Назад") 
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🍎 Apple iOS", callback_data=f"{mp_code}_ios"),
        ],
        [
            InlineKeyboardButton(text="🤖 Android", callback_data=f"{mp_code}_android"),
        ],
        [
            InlineKeyboardButton(text=back_button_text, callback_data="parcel_create")
        ]
    ])
    return keyboard