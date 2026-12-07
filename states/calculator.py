from aiogram.fsm.state import State, StatesGroup

class CalcStates(StatesGroup):
    """Состояния для пошагового сбора данных о грузе."""
    waiting_for_route_from = State()     # 1. Страна отправления
    waiting_for_route_to = State()       # 2. Пункт назначения
    waiting_for_length = State()         # 3. Длина (см)
    waiting_for_width = State()          # 4. Ширина (см)
    waiting_for_height = State()         # 5. Высота (см)
    waiting_for_weight_per_item = State() # 6. Вес 1 шт. (кг)
    waiting_for_quantity = State()       # 7. Количество шт.