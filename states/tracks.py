from aiogram.fsm.state import StatesGroup, State

class TrackStates(StatesGroup):
    waiting_track_number = State()
    waiting_description = State()
    edit_waiting_new_track = State()
    search_track = State()
    label_waiting_name = State()
