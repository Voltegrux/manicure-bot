from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)

from app.config import settings
from app.keyboards.client_kb import main_menu

router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await message.answer(
        f"👋 Добро пожаловать, {message.from_user.first_name or 'дорогой гость'}!\n\n"
        f"Я бот мастера маникюра <b>{settings.MASTER_NAME}</b>.\n"
        f"Здесь вы можете посмотреть портфолио, узнать об услугах и записаться на приём.",
        reply_markup=main_menu(),
        parse_mode="HTML",
    )


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    if message.from_user.id not in settings.admin_ids:
        await message.answer("⛔ Доступ запрещён.")
        return

    from app.keyboards.admin_kb import admin_main_menu

    markup = None
    if settings.WEBAPP_URL:
        markup = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text="🖥 Открыть панель управления",
                web_app=WebAppInfo(url=f"{settings.WEBAPP_URL}/admin"),
            )
        ]])

    await message.answer(
        "👑 <b>Панель администратора</b>",
        reply_markup=admin_main_menu(),
        parse_mode="HTML",
    )
    if markup:
        await message.answer("Или откройте расширенную веб-панель:", reply_markup=markup)


# ── Catch-all: block photo uploads from clients ─────────────────────────────

@router.message(F.photo)
async def block_client_photo(message: Message) -> None:
    if message.from_user.id in settings.admin_ids:
        return  # Admin photos handled by admin router
    await message.answer(
        "📸 Загрузка фото недоступна для клиентов.\n"
        "Если хотите предложить фото для портфолио — свяжитесь с мастером напрямую."
    )
