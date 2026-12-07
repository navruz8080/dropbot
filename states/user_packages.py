from aiogram.fsm.state import StatesGroup, State

class PackageStates(StatesGroup):
    waiting_for_track = State()
    waiting_for_description = State()
