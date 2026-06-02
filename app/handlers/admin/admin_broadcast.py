import asyncio
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, PhotoSize
from sqlalchemy.ext.asyncio import AsyncSession

from app.filters import IsAdmin
from app.keyboards.admin_kb import AdminBroadcastCallback, admin_broadcast_confirm_keyboard
from app.repositories.user_repository import UserRepository
from app.states.admin_states import AdminBroadcastStates

logger = logging.getLogger(__name__)

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(F.text == "📢 Рассылка")
async def admin_broadcast_start(message: Message, state: FSMContext) -> None:
    await state.set_state(AdminBroadcastStates.composing)
    await message.answer(
        "📢 <b>Рассылка</b>\n\n"
        "Отправьте сообщение для рассылки (текст, фото или фото с подписью).\n"
        "Оно будет отправлено всем пользователям бота.",
        parse_mode="HTML",
    )


@router.message(AdminBroadcastStates.composing)
async def admin_broadcast_compose(message: Message, state: FSMContext) -> None:
    data: dict = {}
    if message.photo:
        data["photo_file_id"] = message.photo[-1].file_id
        data["caption"] = message.caption or ""
    elif message.text:
        data["text"] = message.text
    else:
        await message.answer("Поддерживается только текст или фото. Попробуйте ещё раз.")
        return

    await state.update_data(**data)
    await state.set_state(AdminBroadcastStates.confirming)

    preview = data.get("text") or data.get("caption") or "(без текста)"
    await message.answer(
        f"📋 <b>Предпросмотр</b>\n\n{preview}\n\nОтправить всем?",
        reply_markup=admin_broadcast_confirm_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(AdminBroadcastCallback.filter(F.action == "confirm"))
async def admin_broadcast_send(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    data = await state.get_data()
    await state.clear()

    repo = UserRepository(session)
    users = list(await repo.get_all())
    await callback.message.edit_text(f"⏳ Отправка {len(users)} пользователям...")
    await callback.answer()

    sent = 0
    failed = 0
    for user in users:
        try:
            if "photo_file_id" in data:
                await callback.bot.send_photo(
                    chat_id=user.telegram_id,
                    photo=data["photo_file_id"],
                    caption=data.get("caption", ""),
                )
            else:
                await callback.bot.send_message(
                    chat_id=user.telegram_id,
                    text=data["text"],
                )
            sent += 1
        except Exception as exc:
            logger.debug("Broadcast failed for user %s: %s", user.telegram_id, exc)
            failed += 1
        await asyncio.sleep(0.05)  # rate limiting

    await callback.message.answer(
        f"✅ Рассылка завершена!\n📨 Отправлено: {sent}\n❌ Ошибок: {failed}"
    )


@router.callback_query(AdminBroadcastCallback.filter(F.action == "cancel"))
async def admin_broadcast_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("❌ Рассылка отменена.")
    await callback.answer()
