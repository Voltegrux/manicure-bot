from aiogram import F, Router
from aiogram.types import Message

from app.filters import IsAdmin
from app.keyboards.client_kb import main_menu

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(F.text == "👤 Выйти из панели")
async def exit_admin(message: Message) -> None:
    await message.answer("Вы вышли из панели администратора.", reply_markup=main_menu())
