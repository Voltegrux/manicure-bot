from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.models.portfolio import PortfolioCategory
from app.models.service import Service


class AdminServiceCallback(CallbackData, prefix="admsvc"):
    action: str  # view | edit | delete | toggle
    service_id: int


class AdminServiceEditCallback(CallbackData, prefix="admsvced"):
    field: str  # title | description | duration | price
    service_id: int


class AdminPortfolioCallback(CallbackData, prefix="admpf"):
    action: str  # delete | edit_desc
    photo_id: int


class AdminBookingCallback(CallbackData, prefix="admbk"):
    action: str  # cancel | complete | view
    booking_id: int


class AdminBlockedSlotCallback(CallbackData, prefix="admbl"):
    action: str  # delete
    slot_id: int


class AdminStatsCallback(CallbackData, prefix="admst"):
    period: str  # day | week | month


class AdminBroadcastCallback(CallbackData, prefix="admbc"):
    action: str  # confirm | cancel


class AdminBookingsFilterCallback(CallbackData, prefix="admbf"):
    period: str  # today | tomorrow | week | month


def admin_main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="📅 Записи")],
            [KeyboardButton(text="💅 Услуги"), KeyboardButton(text="📸 Портфолио")],
            [KeyboardButton(text="📢 Рассылка"), KeyboardButton(text="⚙️ Настройки")],
            [KeyboardButton(text="👤 Выйти из панели")],
        ],
        resize_keyboard=True,
    )


def admin_services_keyboard(services: list[Service]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for svc in services:
        status = "✅" if svc.is_active else "❌"
        builder.button(
            text=f"{status} {svc.title} — {svc.price}€",
            callback_data=AdminServiceCallback(action="view", service_id=svc.id).pack(),
        )
    builder.button(text="➕ Добавить услугу", callback_data="adm_svc_add")
    builder.adjust(1)
    return builder.as_markup()


def admin_service_detail_keyboard(service_id: int, is_active: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Редактировать", callback_data=AdminServiceCallback(action="edit", service_id=service_id).pack())
    toggle_text = "❌ Деактивировать" if is_active else "✅ Активировать"
    builder.button(text=toggle_text, callback_data=AdminServiceCallback(action="toggle", service_id=service_id).pack())
    builder.button(text="🗑 Удалить", callback_data=AdminServiceCallback(action="delete", service_id=service_id).pack())
    builder.button(text="◀ Назад", callback_data="adm_svc_list")
    builder.adjust(1)
    return builder.as_markup()


def admin_service_edit_keyboard(service_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📝 Название",      callback_data=AdminServiceEditCallback(field="title",       service_id=service_id).pack())
    builder.button(text="📋 Описание",      callback_data=AdminServiceEditCallback(field="description", service_id=service_id).pack())
    builder.button(text="⏱ Длительность",  callback_data=AdminServiceEditCallback(field="duration",    service_id=service_id).pack())
    builder.button(text="💶 Цена",          callback_data=AdminServiceEditCallback(field="price",       service_id=service_id).pack())
    builder.button(text="◀ Назад",          callback_data=AdminServiceCallback(action="view",           service_id=service_id).pack())
    builder.adjust(2)
    return builder.as_markup()


def admin_portfolio_cat_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    cats = [
        (PortfolioCategory.MANICURE, "💅 Маникюр"),
        (PortfolioCategory.PEDICURE, "🦶 Педикюр"),
        (PortfolioCategory.DESIGN, "🎨 Дизайн"),
        (PortfolioCategory.EXTENSION, "✨ Наращивание"),
    ]
    for cat, label in cats:
        builder.button(text=label, callback_data=f"adm_pf_cat:{cat.value}")
    builder.adjust(2)
    return builder.as_markup()


def admin_photo_keyboard(photo_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✏️ Изменить описание",
        callback_data=AdminPortfolioCallback(action="edit_desc", photo_id=photo_id).pack(),
    )
    builder.button(
        text="🗑 Удалить фото",
        callback_data=AdminPortfolioCallback(action="delete", photo_id=photo_id).pack(),
    )
    builder.adjust(1)
    return builder.as_markup()


def admin_bookings_filter_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Сегодня", callback_data=AdminBookingsFilterCallback(period="today").pack())
    builder.button(text="Завтра", callback_data=AdminBookingsFilterCallback(period="tomorrow").pack())
    builder.button(text="Неделя", callback_data=AdminBookingsFilterCallback(period="week").pack())
    builder.button(text="Месяц", callback_data=AdminBookingsFilterCallback(period="month").pack())
    builder.adjust(2)
    return builder.as_markup()


def admin_booking_detail_keyboard(booking_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✅ Завершить",
        callback_data=AdminBookingCallback(action="complete", booking_id=booking_id).pack(),
    )
    builder.button(
        text="❌ Отменить",
        callback_data=AdminBookingCallback(action="cancel", booking_id=booking_id).pack(),
    )
    builder.adjust(2)
    return builder.as_markup()


def admin_stats_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="День", callback_data=AdminStatsCallback(period="day").pack())
    builder.button(text="Неделя", callback_data=AdminStatsCallback(period="week").pack())
    builder.button(text="Месяц", callback_data=AdminStatsCallback(period="month").pack())
    builder.adjust(3)
    return builder.as_markup()


def admin_broadcast_confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Отправить всем", callback_data=AdminBroadcastCallback(action="confirm").pack())
    builder.button(text="❌ Отмена", callback_data=AdminBroadcastCallback(action="cancel").pack())
    builder.adjust(2)
    return builder.as_markup()


def admin_schedule_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🚫 Заблокировать время", callback_data="adm_sch_block")
    builder.button(text="📋 Активные блокировки", callback_data="adm_sch_list_blocks")
    builder.button(text="⏰ Рабочие часы", callback_data="adm_sch_hours")
    builder.button(text="📅 Рабочие дни", callback_data="adm_sch_days")
    builder.adjust(1)
    return builder.as_markup()


def confirm_keyboard(confirm_data: str, cancel_data: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Да", callback_data=confirm_data)
    builder.button(text="❌ Нет", callback_data=cancel_data)
    builder.adjust(2)
    return builder.as_markup()
