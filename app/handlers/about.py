from aiogram import Router, F
from aiogram.types import Message

from app.config import settings

router = Router()


@router.message(F.text == "ℹ️ О мастере")
async def about_master(message: Message) -> None:
    text = (
        f"<b>👤 О мастере</b>\n\n"
        f"🌸 <b>{settings.MASTER_NAME}</b>\n"
        f"⏳ Опыт работы: {settings.MASTER_EXPERIENCE}\n\n"
        f"{settings.MASTER_ABOUT}\n\n"
        f"✅ Использую только профессиональные материалы\n"
        f"✅ Соблюдаю все нормы санитарии\n"
        f"✅ Работаю по предварительной записи\n"
        f"✅ Гарантия качества на все работы"
    )
    await message.answer(text, parse_mode="HTML")
