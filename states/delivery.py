from aiogram.fsm.state import State, StatesGroup

class DeliveryOrder(StatesGroup):
    """
    Последовательные состояния оформления доставки.
    """

    # Подтверждение габаритов
    confirm_dimensions = State()

    # Данные клиента
    waiting_for_name = State()
    waiting_for_phone = State()
    waiting_for_comment = State()

    # Списание бонусов (обязательно!)
    check_bonus_debit = State()

    # Финальное подтверждение заказа
    confirm_order = State()
