from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from services.translations import translations

# --- Вспомогательная функция для создания плитки (3 в ряд) ---
# ОСТАВЛЕНО: Хотя она больше не используется, она может быть полезна в будущем.
def create_tiled_keyboard(buttons: list[str], row_width: int = 3, add_back_button: bool = False, back_text: str = None) -> ReplyKeyboardMarkup:
    """Создает клавиатуру-плитку из списка строк."""
    
    # 1. Создаем список объектов KeyboardButton
    keyboard_buttons = [KeyboardButton(text=b) for b in buttons]
    
    # 2. Разделяем список на строки заданной ширины
    tiled_keyboard = []
    for i in range(0, len(keyboard_buttons), row_width):
        tiled_keyboard.append(keyboard_buttons[i:i + row_width])
        
    # 3. Добавляем кнопку "Назад", если требуется
    if add_back_button and back_text:
        tiled_keyboard.append([KeyboardButton(text=back_text)])
        
    return ReplyKeyboardMarkup(
        keyboard=tiled_keyboard,
        resize_keyboard=True,
        # Одноразовая клавиатура, чтобы убрать ее после использования номера телефона
        one_time_keyboard=True 
    )

# --- Функции клавиатур ---

# -------------------------------------------------------------------------
# ✅ ЕДИНСТВЕННАЯ REPLY-КЛАВИАТУРА: ОТПРАВКА КОНТАКТА
# -------------------------------------------------------------------------
def get_contact_keyboard(lang: str) -> ReplyKeyboardMarkup:
    """
    Клавиатура для запроса номера телефона (единственная Reply-клавиатура).
    """
    # Получаем текст кнопки из переводов
    try:
        contact_text = translations["buttons"][lang]["send_contact"]
    except (KeyError, TypeError):
        contact_text = "📞 Отправить свой номер телефона"

    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=contact_text, request_contact=True) 
            ]
        ],
        resize_keyboard=True,
        # Скрываем клавиатуру сразу после использования
        one_time_keyboard=True 
    )

# ❗ Все остальные функции Reply-клавиатур (language_keyboard, main_menu_keyboard, routes_keyboard, 
# back_menu_keyboard, confirm_dimensions_keyboard, confirm_final_keyboard) - УДАЛЕНЫ.