from aiogram.fsm.state import State, StatesGroup

class Registration(StatesGroup):
    """Состояния для регистрации пользователя."""

    get_full_name = State()    # 1. Получить ФИО
    get_phone_number = State() # 2. Получить телефон
    choose_pvz = State()       # 3. Выбор ПВЗ
    confirm_data = State()     # 4. Финальное подтверждение
