# keyboards/__init__.py

# --- Reply-клавиатуры (Оставлена только функция контакта) ---
from .keyboards import get_contact_keyboard

# --- Inline-клавиатуры ---
from .inline import (
    get_main_menu_inline_keyboard, 
    get_language_inline_keyboard, 
    get_routes_inline_keyboard, 
    # ОБНОВЛЕНИЕ: Замена старой функции на новые, используемые в order_placement.py
    get_menu_inline_keyboard,          # <-- Заменили get_back_to_menu_inline_keyboard
    get_back_and_menu_inline_keyboard, # <-- Новая функция "Назад + Меню"
    # get_comment_skip_keyboard,       # ❌ УДАЛЕНО: Эта функция была удалена из inline.py
    # --------------------------------------------------------
    get_confirm_dimensions_inline_keyboard,
    get_bonus_debit_keyboard,
    # ❗ ВНИМАНИЕ: Если get_confirm_order_keyboard_with_manager 
    # будет использоваться вместо get_confirm_order_keyboard, 
    # нужно импортировать её:
    # get_confirm_order_keyboard_with_manager, 
    get_confirm_order_keyboard,
    get_confirm_registration_inline_keyboard,
    get_profile_inline_keyboard
)

# --- Административные клавиатуры (Оставлены без изменений) ---
from .admin_keyboard import admin_main_kb, admin_back_kb