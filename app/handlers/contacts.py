from aiogram import Router, F
from aiogram.types import Message

from app.config import settings

router = Router()


@router.message(F.text == "📍 Контакты")
async def contacts(message: Message) -> None:
    lines = [
        "<b>📍 Контакты мастера</b>\n",
        f"📞 Телефон: {settings.MASTER_PHONE}",
        f"📌 Адрес: {settings.MASTER_ADDRESS}",
    ]
    if settings.MASTER_INSTAGRAM:
        handle = settings.MASTER_INSTAGRAM.lstrip("@")
        lines.append(f'📸 Instagram: <a href="https://instagram.com/{handle}">{settings.MASTER_INSTAGRAM}</a>')
    if settings.MASTER_TELEGRAM:
        handle = settings.MASTER_TELEGRAM.lstrip("@")
        lines.append(f'💬 Telegram: <a href="https://t.me/{handle}">{settings.MASTER_TELEGRAM}</a>')

    await message.answer("\n".join(lines), parse_mode="HTML")

    if settings.MASTER_LATITUDE and settings.MASTER_LONGITUDE:
        await message.answer_location(
            latitude=settings.MASTER_LATITUDE,
            longitude=settings.MASTER_LONGITUDE,
        )
