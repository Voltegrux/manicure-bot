from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.filters import IsAdmin
from app.keyboards.admin_kb import (
    AdminBookingCallback,
    AdminBookingsFilterCallback,
    admin_booking_detail_keyboard,
    admin_bookings_filter_keyboard,
)
from app.models.booking import BookingStatus
from app.repositories.blocked_slot_repository import BlockedSlotRepository
from app.repositories.booking_repository import BookingRepository
from app.repositories.settings_repository import SettingsRepository
from app.services.booking_service import BookingService

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

TZ = timezone.utc


@router.message(F.text == "📅 Записи")
async def admin_bookings_menu(message: Message) -> None:
    await message.answer(
        "📅 <b>Записи</b>\n\nВыберите период:",
        reply_markup=admin_bookings_filter_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(AdminBookingsFilterCallback.filter())
async def admin_bookings_filtered(
    callback: CallbackQuery,
    callback_data: AdminBookingsFilterCallback,
    session: AsyncSession,
) -> None:
    now = datetime.now(TZ)
    period = callback_data.period
    if period == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        label = "Сегодня"
    elif period == "tomorrow":
        start = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        label = "Завтра"
    elif period == "week":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(weeks=1)
        label = "Неделя"
    else:  # month
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = (start + timedelta(days=32)).replace(day=1)
        label = "Месяц"

    repo = BookingRepository(session)
    bookings = await repo.get_by_filter(start, end)

    await callback.answer()

    if not bookings:
        await callback.message.edit_text(f"📅 <b>{label}</b> — нет записей.", parse_mode="HTML")
        return

    await callback.message.edit_text(
        f"📅 <b>{label}</b> — {len(bookings)} записей:", parse_mode="HTML"
    )

    for b in bookings:
        status_map = {
            BookingStatus.CONFIRMED.value: "✅",
            BookingStatus.PENDING.value: "⏳",
            BookingStatus.CANCELLED.value: "❌",
            BookingStatus.COMPLETED.value: "🏆",
        }
        icon = status_map.get(b.status, "")
        dt = b.start_time.strftime("%d.%m.%Y %H:%M")
        username = f"@{b.user.username}" if b.user.username else "—"
        text = (
            f"{icon} <b>{b.service.title}</b>\n"
            f"👤 {b.user.display_name()} ({username})\n"
            f"📅 {dt}"
        )
        markup = admin_booking_detail_keyboard(b.id) if b.status == BookingStatus.CONFIRMED.value else None
        await callback.message.answer(text, reply_markup=markup, parse_mode="HTML")


@router.callback_query(AdminBookingCallback.filter(F.action == "cancel"))
async def admin_cancel_booking(
    callback: CallbackQuery,
    callback_data: AdminBookingCallback,
    session: AsyncSession,
) -> None:
    repo = BookingRepository(session)
    booking = await repo.get_by_id(callback_data.booking_id)
    if not booking:
        await callback.answer("Запись не найдена.")
        return

    svc = BookingService(
        booking_repo=repo,
        settings_repo=SettingsRepository(session),
        blocked_slot_repo=BlockedSlotRepository(session),
    )
    await svc.cancel_booking(booking)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("✅ Запись отменена.")

    dt = booking.start_time.strftime("%d.%m.%Y в %H:%M")
    try:
        await callback.bot.send_message(
            chat_id=booking.user.telegram_id,
            text=(
                f"❌ Ваша запись была отменена мастером.\n\n"
                f"💅 {booking.service.title}\n"
                f"📅 {dt}\n\n"
                f"Пожалуйста, свяжитесь с мастером для уточнений."
            ),
        )
    except Exception:
        pass


@router.callback_query(AdminBookingCallback.filter(F.action == "complete"))
async def admin_complete_booking(
    callback: CallbackQuery,
    callback_data: AdminBookingCallback,
    session: AsyncSession,
) -> None:
    repo = BookingRepository(session)
    booking = await repo.get_by_id(callback_data.booking_id)
    if not booking:
        await callback.answer("Запись не найдена.")
        return

    svc = BookingService(
        booking_repo=repo,
        settings_repo=SettingsRepository(session),
        blocked_slot_repo=BlockedSlotRepository(session),
    )
    await svc.complete_booking(booking)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("✅ Запись завершена.")
