from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

def admin_main_kb() -> ReplyKeyboardMarkup:
    """Основная клавиатура админ-панели."""
    
    # Создаем массив строк кнопок (список списков KeyboardButton)
    keyboard_layout = [
        [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="📨 Рассылка")],
        [KeyboardButton(text="👤 Пользователи"), KeyboardButton(text="📦 Заказы")],
        [KeyboardButton(text="📮 Посылки"), KeyboardButton(text="🎁 Рефералы")],
        [KeyboardButton(text="➕ Добавить посылку")],
        [KeyboardButton(text="🔍 Поиск пользователя")],
        [KeyboardButton(text="📥 Экспорты"), KeyboardButton(text="🧩 Услуги (заявки)")],
        [KeyboardButton(text="🛒 Маркет (заявки)")],
        [KeyboardButton(text="⬅️ В меню пользователя")]
    ]
    
    # Передаем массив в конструктор через аргумент 'keyboard='
    kb = ReplyKeyboardMarkup(
        keyboard=keyboard_layout,
        resize_keyboard=True,
        one_time_keyboard=False # Опционально, но полезно
    )
    return kb

def admin_back_kb() -> ReplyKeyboardMarkup:
    """Клавиатура для возврата в админ-панель (используется при вводе данных)."""
    
    keyboard_layout = [
        [KeyboardButton(text="❌ Отменить")],
        [KeyboardButton(text="⬅️ Назад в админ-панель")]
    ]
    
    kb = ReplyKeyboardMarkup(
        keyboard=keyboard_layout,
        resize_keyboard=True,
        # False: иначе после одного нажатия клавиатура скрывается и не восстанавливается,
        # пока бот снова не пришлёт reply_markup (часто «пропадали» кнопки админки).
        one_time_keyboard=False,
    )
    return kb


def admin_batch_collect_kb() -> ReplyKeyboardMarkup:
    """Сбор фото для пакетной приёмки Иу."""
    keyboard_layout = [
        [KeyboardButton(text="✅ Готово — обработать")],
        [KeyboardButton(text="❌ Отменить")],
        [KeyboardButton(text="⬅️ Назад в админ-панель")],
    ]
    return ReplyKeyboardMarkup(
        keyboard=keyboard_layout,
        resize_keyboard=True,
        one_time_keyboard=False,
    )


def admin_add_package_session_kb() -> ReplyKeyboardMarkup:
    """Клавиатура для пакетного добавления посылок одному пользователю."""
    keyboard_layout = [
        [KeyboardButton(text="✅ Завершить добавление")],
        [KeyboardButton(text="❌ Отменить")],
        [KeyboardButton(text="⬅️ Назад в админ-панель")],
    ]

    kb = ReplyKeyboardMarkup(
        keyboard=keyboard_layout,
        resize_keyboard=True,
        one_time_keyboard=False,
    )
    return kb

def admin_main_inline_kb(pending_market: int = 0) -> InlineKeyboardMarkup:
    """Inline-кнопки быстрого доступа в админ-панели."""
    market_label = (
        f"🛒 Маркет ({pending_market})" if pending_market else "🛒 Маркет (заявки)"
    )
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=market_label, callback_data="admin_market_menu")],
        [InlineKeyboardButton(text="🧩 Услуги (заявки)", callback_data="admin_services_req_new")],
    ])

def admin_broadcast_confirm_kb() -> InlineKeyboardMarkup:
    """Клавиатура для подтверждения/отмены запуска рассылки."""
    # Для InlineKeyboardMarkup ваш код был верным, так как вы сразу передавали inline_keyboard=...
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🧪 Тест себе", callback_data="admin_test_broadcast"),
        ],
        [
            InlineKeyboardButton(text="✅ Подтвердить и запустить", callback_data="admin_confirm_broadcast"),
        ],
        [
            InlineKeyboardButton(text="❌ Отменить рассылку", callback_data="admin_cancel_broadcast"),
        ]
    ])