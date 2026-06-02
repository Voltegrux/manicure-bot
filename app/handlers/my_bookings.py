from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.keyboards.client_kb import MyBookingCallback, my_booking_keyboard
from app.models.booking import BookingStatus
from app.models.user import User
from app.repositories.blocked_slot_repository import BlockedSlotRepository
from app.repositories.booking_repository import BookingRepository
from app.repositories.service_repository import ServiceRepository
from app.repositories.settings_repository import SettingsRepository
from app.services.booking_service import BookingService
from app.states.booking_states import BookingStates

router = Router()
TZ = timezone.utc


@router.message(F.text == "🗓 Мои записи")
async def my_bookings(message: Message, session: AsyncSession, db_user: User) -> None:
    now = datetime.now(TZ)
    repo = BookingRepository(session)
    upcoming = await repo.get_user_upcoming(db_user.id, now)
    past = await repo.get_user_past(db_user.id, now)

    if not upcoming and not past:
        await message.answer("У вас пока нет записей. Запишитесь через «📅 Записаться»!")
        return

    if upcoming:
        await message.answer("<b>📅 Предстоящие записи:</b>", parse_mode="HTML")
        for b in upcoming:
            dt = b.start_time.strftime("%d.%m.%Y в %H:%M")
            await message.answer(
                f"💅 <b>{b.service.title}</b>\n"
                f"📅 {dt}\n"
                f"💶 {b.service.price}€",
                reply_markup=my_booking_keyboard(b.id),
                parse_mode="HTML",
            )

    if past:
        lines = ["<b>📋 Прошедшие записи:</b>"]
        for b in past:
            dt = b.start_time.strftime("%d.%m.%Y")
            status_map = {
                BookingStatus.CONFIRMED.value: "✅",
                BookingStatus.CANCELLED.value: "❌",
                BookingStatus.COMPLETED.value: "🏆",
                BookingStatus.PENDING.value: "⏳",
            }
            icon = status_map.get(b.status, "")
            lines.append(f"{icon} {b.service.title} — {dt}")
        await message.answer("\n".join(lines), parse_mode="HTML")


@router.callback_query(MyBookingCallback.filter(F.action == "cancel"))
async def cancel_booking(
    callback: CallbackQuery,
    callback_data: MyBookingCallback,
    session: AsyncSession,
    db_user: User,
) -> None:
    repo = BookingRepository(session)
    booking = await repo.get_by_id(callback_data.booking_id)

    if not booking or booking.user_id != db_user.id:
        await callback.answer("Запись не найдена.", show_alert=True)
        return

    if booking.status != BookingStatus.CONFIRMED.value:
        await callback.answer("Эту запись нельзя отменить.", show_alert=True)
        return

    svc = BookingService(
        booking_repo=repo,
        settings_repo=SettingsRepository(session),
        blocked_slot_repo=BlockedSlotRepository(session),
    )
    await svc.cancel_booking(booking)

    dt = booking.start_time.strftime("%d.%m.%Y в %H:%M")
    await callback.message.edit_text(
        f"❌ Запись на <b>{booking.service.title}</b> ({dt}) отменена.",
        parse_mode="HTML",
    )
    await callback.answer()

    from app.config import settings as cfg

    for admin_id in cfg.admin_ids:
        try:
            await callback.bot.send_message(
                chat_id=admin_id,
                text=(
                    f"❌ <b>Клиент отменил запись</b>\n\n"
                    f"👤 {booking.user.display_name()}\n"
                    f"💅 {booking.service.title}\n"
                    f"📅 {dt}"
                ),
                parse_mode="HTML",
            )
        except Exception:
            pass


@router.callback_query(MyBookingCallback.filter(F.action == "reschedule"))
async def reschedule_booking(
    callback: CallbackQuery,
    callback_data: MyBookingCallback,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
) -> None:
    repo = BookingRepository(session)
    booking = await repo.get_by_id(callback_data.booking_id)

    if not booking or booking.user_id != db_user.id:
        await callback.answer("Запись не найдена.", show_alert=True)
        return

    service = await ServiceRepository(session).get_by_id(booking.service_id)
    if not service:
        await callback.answer("Ошибка.")
        return

    svc = BookingService(
        booking_repo=repo,
        settings_repo=SettingsRepository(session),
        blocked_slot_repo=BlockedSlotRepository(session),
    )

    # Cancel existing
    await svc.cancel_booking(booking)

    # Start new booking flow
    from datetime import date

    from app.keyboards.client_kb import calendar_keyboard

    available_dates = await svc.get_available_dates(service, days_ahead=30)
    if not available_dates:
        await callback.answer("Нет свободного времени в ближайшие 30 дней.", show_alert=True)
        return

    today = date.today()
    available_set = set(available_dates)

    await state.set_state(BookingStates.choosing_date)
    await state.update_data(
        service_id=service.id,
        service_title=service.title,
        available_dates=[d.isoformat() for d in available_dates],
    )

    await callback.message.edit_text(
        f"📅 Перенос записи — выберите новую дату для <b>{service.title}</b>:",
        reply_markup=calendar_keyboard(today.year, today.month, available_set),
        parse_mode="HTML",
    )
    await callback.answer()
