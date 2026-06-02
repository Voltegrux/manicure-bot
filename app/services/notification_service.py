import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot

from app.models.booking import Booking, BookingStatus
from app.repositories.booking_repository import BookingRepository

logger = logging.getLogger(__name__)

TZ = timezone.utc


async def send_reminders(bot: Bot, booking_repo: BookingRepository) -> None:
    now = datetime.now(TZ)

    # 24-hour reminders
    window_24h_start = now + timedelta(hours=23, minutes=50)
    window_24h_end = now + timedelta(hours=24, minutes=10)
    bookings_24h = await booking_repo.get_pending_reminders_24h(window_24h_start, window_24h_end)
    for booking in bookings_24h:
        try:
            await _send_reminder(bot, booking, hours=24)
            booking.reminder_24h_sent = True
            await booking_repo.save(booking)
        except Exception as exc:
            logger.warning("Failed to send 24h reminder for booking %s: %s", booking.id, exc)

    # 2-hour reminders
    window_2h_start = now + timedelta(hours=1, minutes=50)
    window_2h_end = now + timedelta(hours=2, minutes=10)
    bookings_2h = await booking_repo.get_pending_reminders_2h(window_2h_start, window_2h_end)
    for booking in bookings_2h:
        try:
            await _send_reminder(bot, booking, hours=2)
            booking.reminder_2h_sent = True
            await booking_repo.save(booking)
        except Exception as exc:
            logger.warning("Failed to send 2h reminder for booking %s: %s", booking.id, exc)


async def _send_reminder(bot: Bot, booking: Booking, hours: int) -> None:
    dt = booking.start_time.strftime("%d.%m.%Y в %H:%M")
    if hours == 24:
        text = (
            f"⏰ <b>Напоминание о записи</b>\n\n"
            f"Завтра вы записаны на:\n"
            f"💅 Услуга: {booking.service.title}\n"
            f"📅 {dt}\n\n"
            f"Ждём вас! Если планы изменились — отмените запись в разделе «Мои записи»."
        )
    else:
        text = (
            f"⏰ <b>Напоминание</b>\n\n"
            f"Через 2 часа у вас запись:\n"
            f"💅 Услуга: {booking.service.title}\n"
            f"📅 {dt}\n\n"
            f"Ждём вас! 💖"
        )
    await bot.send_message(
        chat_id=booking.user.telegram_id,
        text=text,
        parse_mode="HTML",
    )


async def request_reviews(bot: Bot, booking_repo: BookingRepository) -> None:
    now = datetime.now(TZ)
    completed_bookings = await booking_repo.get_completed_no_review(before=now)
    for booking in completed_bookings:
        try:
            await _send_review_request(bot, booking)
            booking.review_requested = True
            await booking_repo.save(booking)
        except Exception as exc:
            logger.warning("Failed to request review for booking %s: %s", booking.id, exc)


async def _send_review_request(bot: Bot, booking: Booking) -> None:
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    from app.keyboards.client_kb import RatingCallback

    buttons = [
        [
            InlineKeyboardButton(
                text=f"{'⭐' * i}",
                callback_data=RatingCallback(booking_id=booking.id, rating=i).pack(),
            )
            for i in range(1, 6)
        ]
    ]
    markup = InlineKeyboardMarkup(inline_keyboard=buttons)
    await bot.send_message(
        chat_id=booking.user.telegram_id,
        text=(
            f"🌸 Надеемся, вам понравился визит!\n\n"
            f"Оцените услугу <b>{booking.service.title}</b>:"
        ),
        reply_markup=markup,
        parse_mode="HTML",
    )
