from aiogram.fsm.state import State, StatesGroup


class AdminServiceStates(StatesGroup):
    entering_title = State()
    entering_description = State()
    entering_duration = State()
    entering_price = State()
    editing_field = State()


class AdminPortfolioStates(StatesGroup):
    choosing_category = State()
    uploading_photo = State()
    entering_description = State()
    editing_description = State()


class AdminScheduleStates(StatesGroup):
    choosing_action = State()
    entering_block_start = State()
    entering_block_end = State()
    entering_block_reason = State()
    setting_work_hours = State()
    setting_work_days = State()


class AdminBroadcastStates(StatesGroup):
    composing = State()
    confirming = State()
