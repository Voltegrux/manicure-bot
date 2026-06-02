from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    choosing_service = State()
    choosing_date = State()
    choosing_time = State()
    confirming = State()
    rescheduling = State()


class ReviewStates(StatesGroup):
    waiting_text = State()
