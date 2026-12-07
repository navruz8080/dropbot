# states.py

from aiogram.fsm.state import State, StatesGroup

class AdminBroadcast(StatesGroup):
    """Состояния для процесса рассылки."""
    waiting_for_segment = State()
    waiting_for_text = State()
    waiting_for_confirmation = State()


class AdminSearchUser(StatesGroup):
    """Поиск пользователя в админке — отдельно от рассылки."""
    waiting_for_query = State()


class AdminAddPackage(StatesGroup):
    """Состояния для процесса добавления посылки админом."""
    waiting_for_user_search = State()
    waiting_for_track_number = State()
    waiting_for_description = State()


class AdminQuickAdd(StatesGroup):
    """Быстрое добавление: трек → категория → пользователь → по кругу."""
    scanning = State()


class AdminBatchIntake(StatesGroup):
    """Пакетная приёмка фото этикеток Иу."""
    collecting_photos = State()
    reviewing = State()
    manual_user = State()
