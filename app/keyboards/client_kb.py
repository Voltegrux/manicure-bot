import calendar
from datetime import date, datetime

from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.models.portfolio import PortfolioCategory
from app.models.service import Service

MONTH_NAMES = [
    "", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]
WEEK_DAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


# ── Callback factories ──────────────────────────────────────────────────────

class ServiceCallback(CallbackData, prefix="svc"):
    service_id: int


class CalendarCallback(CallbackData, prefix="cal"):
    action: str  # select | prev | next | ignore
    year: int
    month: int
    day: int


class TimeSlotCallback(CallbackData, prefix="ts"):
    year: int
    month: int
    day: int
    hour: int
    minute: int


class BookingActionCallback(CallbackData, prefix="bact"):
    action: str  # confirm | cancel
    booking_id: int  # 0 for new (pre-confirm), actual id for manage


class MyBookingCallback(CallbackData, prefix="mybk"):
    action: str  # cancel | reschedule | noop
    booking_id: int


class PortfolioCatCallback(CallbackData, prefix="pfcat"):
    category: str


class RatingCallback(CallbackData, prefix="rate"):
    booking_id: int
    rating: int


class ReviewTextCallback(CallbackData, prefix="revtxt"):
    booking_id: int
    rating: int
    skip: bool


# ── Static keyboards ────────────────────────────────────────────────────────

def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📸 Портфолио"), KeyboardButton(text="💅 Услуги и цены")],
            [KeyboardButton(text="📅 Записаться"), KeyboardButton(text="🗓 Мои записи")],
            [KeyboardButton(text="ℹ️ О мастере"), KeyboardButton(text="📍 Контакты")],
        ],
        resize_keyboard=True,
    )


def portfolio_categories() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    cats = [
        (PortfolioCategory.MANICURE, "💅 Маникюр"),
        (PortfolioCategory.PEDICURE, "🦶 Педикюр"),
        (PortfolioCategory.DESIGN, "🎨 Дизайн"),
        (PortfolioCategory.EXTENSION, "✨ Наращивание"),
    ]
    for cat, label in cats:
        builder.button(text=label, callback_data=PortfolioCatCallback(category=cat.value).pack())
    builder.adjust(2)
    return builder.as_markup()


def services_keyboard(services: list[Service]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for svc in services:
        builder.button(
            text=f"{svc.title} — {svc.price}€",
            callback_data=ServiceCallback(service_id=svc.id).pack(),
        )
    builder.adjust(1)
    return builder.as_markup()


def calendar_keyboard(
    year: int,
    month: int,
    available_dates: set[date],
) -> InlineKeyboardMarkup:
    today = date.today()
    builder = InlineKeyboardBuilder()

    prev_month = month - 1 if month > 1 else 12
    prev_year = year if month > 1 else year - 1
    next_month = month + 1 if month < 12 else 1
    next_year = year if month < 12 else year + 1

    builder.row(
        InlineKeyboardButton(
            text="◀",
            callback_data=CalendarCallback(action="prev", year=prev_year, month=prev_month, day=0).pack(),
        ),
        InlineKeyboardButton(
            text=f"{MONTH_NAMES[month]} {year}",
            callback_data=CalendarCallback(action="ignore", year=year, month=month, day=0).pack(),
        ),
        InlineKeyboardButton(
            text="▶",
            callback_data=CalendarCallback(action="next", year=next_year, month=next_month, day=0).pack(),
        ),
    )

    # Day headers
    for day_name in WEEK_DAYS:
        builder.button(
            text=day_name,
            callback_data=CalendarCallback(action="ignore", year=year, month=month, day=0).pack(),
        )
    builder.adjust(7)

    # Calendar days
    cal = calendar.monthcalendar(year, month)
    for week in cal:
        for weekday_num in week:
            if weekday_num == 0:
                builder.button(
                    text=" ",
                    callback_data=CalendarCallback(action="ignore", year=year, month=month, day=0).pack(),
                )
            else:
                d = date(year, month, weekday_num)
                if d in available_dates:
                    builder.button(
                        text=str(weekday_num),
                        callback_data=CalendarCallback(
                            action="select", year=year, month=month, day=weekday_num
                        ).pack(),
                    )
                else:
                    builder.button(
                        text=f"·",
                        callback_data=CalendarCallback(action="ignore", year=year, month=month, day=0).pack(),
                    )
        builder.adjust(7)

    return builder.as_markup()


def time_slots_keyboard(slots: list[datetime]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for slot in slots:
        builder.button(
            text=slot.strftime("%H:%M"),
            callback_data=TimeSlotCallback(
                year=slot.year,
                month=slot.month,
                day=slot.day,
                hour=slot.hour,
                minute=slot.minute,
            ).pack(),
        )
    builder.adjust(3)
    return builder.as_markup()


def booking_confirm_keyboard(service_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data=f"bconfirm:yes:{service_id}")
    builder.button(text="❌ Отмена", callback_data=f"bconfirm:no:{service_id}")
    builder.adjust(2)
    return builder.as_markup()


def my_booking_keyboard(booking_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="❌ Отменить запись",
        callback_data=MyBookingCallback(action="cancel", booking_id=booking_id).pack(),
    )
    builder.button(
        text="🔄 Перенести",
        callback_data=MyBookingCallback(action="reschedule", booking_id=booking_id).pack(),
    )
    builder.adjust(1)
    return builder.as_markup()


def review_text_keyboard(booking_id: int, rating: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="Пропустить",
        callback_data=ReviewTextCallback(booking_id=booking_id, rating=rating, skip=True).pack(),
    )
    return builder.as_markup()


def cancel_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отмена", callback_data="cancel_flow")
    return builder.as_markup()
