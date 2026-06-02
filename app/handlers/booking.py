from datetime import date, datetime, timezone

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.keyboards.client_kb import (
    CalendarCallback,
    ServiceCallback,
    TimeSlotCallback,
    calendar_keyboard,
    services_keyboard,
    time_slots_keyboard,
)
from app.models.user import User
from app.repositories.blocked_slot_repository import BlockedSlotRepository
from app.repositories.booking_repository import BookingRepository
from app.repositories.service_repository import ServiceRepository
from app.repositories.settings_repository import SettingsRepository
from app.services.booking_service import BookingService
from app.states.booking_states import BookingStates

router = Router()
TZ = timezone.utc


@router.message(F.text == "📅 Записаться")
async def booking_start(message: Message, state: FSMContext, session: AsyncSession) -> None:
    repo = ServiceRepository(session)
    services = await repo.get_active()
    if not services:
        await message.answer("Пока нет доступных услуг. Попробуйте позже.")
        return
    await state.set_state(BookingStates.choosing_service)
    await message.answer(
        "💅 <b>Запись</b>\n\nВыберите услугу:",
        reply_markup=services_keyboard(services),
        parse_mode="HTML",
    )


@router.callback_query(ServiceCallback.filter(), BookingStates.choosing_service)
async def booking_service_chosen(
    callback: CallbackQuery,
    callback_data: ServiceCallback,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    repo = ServiceRepository(session)
    service = await repo.get_by_id(callback_data.service_id)
    if not service:
        await callback.answer("Услуга не найдена.")
        return

    svc = BookingService(
        booking_repo=BookingRepository(session),
        settings_repo=SettingsRepository(session),
        blocked_slot_repo=BlockedSlotRepository(session),
    )
    available_dates = await svc.get_available_dates(service, days_ahead=30)

    if not available_dates:
        await callback.answer("Нет свободного времени в ближайшие 30 дней.", show_alert=True)
        return

    await state.update_data(service_id=service.id, service_title=service.title)
    await state.set_state(BookingStates.choosing_date)

    today = date.today()
    available_set = set(available_dates)

    await callback.message.edit_text(
        f"📅 Выберите дату для <b>{service.title}</b>:",
        reply_markup=calendar_keyboard(today.year, today.month, available_set),
        parse_mode="HTML",
    )
    # Store available dates in state (as ISO strings)
    await state.update_data(available_dates=[d.isoformat() for d in available_dates])
    await callback.answer()


@router.callback_query(CalendarCallback.filter(F.action == "ignore"), BookingStates.choosing_date)
async def cal_ignore(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query(CalendarCallback.filter(F.action.in_({"prev", "next"})), BookingStates.choosing_date)
async def cal_navigate(
    callback: CallbackQuery,
    callback_data: CalendarCallback,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    available_dates = {date.fromisoformat(d) for d in data.get("available_dates", [])}
    service_title = data.get("service_title", "")

    await callback.message.edit_reply_markup(
        reply_markup=calendar_keyboard(callback_data.year, callback_data.month, available_dates)
    )
    await callback.answer()


@router.callback_query(CalendarCallback.filter(F.action == "select"), BookingStates.choosing_date)
async def cal_date_selected(
    callback: CallbackQuery,
    callback_data: CalendarCallback,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    data = await state.get_data()
    chosen_date = date(callback_data.year, callback_data.month, callback_data.day)

    service = await ServiceRepository(session).get_by_id(data["service_id"])
    if not service:
        await callback.answer("Ошибка: услуга не найдена.")
        return

    svc = BookingService(
        booking_repo=BookingRepository(session),
        settings_repo=SettingsRepository(session),
        blocked_slot_repo=BlockedSlotRepository(session),
    )
    slots = await svc.get_available_slots(chosen_date, service.duration_minutes)

    if not slots:
        await callback.answer("На этот день нет свободного времени.", show_alert=True)
        return

    await state.update_data(chosen_date=chosen_date.isoformat())
    await state.set_state(BookingStates.choosing_time)

    await callback.message.edit_text(
        f"⏰ <b>{chosen_date.strftime('%d.%m.%Y')}</b> — выберите время:",
        reply_markup=time_slots_keyboard(slots),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(TimeSlotCallback.filter(), BookingStates.choosing_time)
async def time_slot_selected(
    callback: CallbackQuery,
    callback_data: TimeSlotCallback,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    data = await state.get_data()
    service = await ServiceRepository(session).get_by_id(data["service_id"])
    if not service:
        await callback.answer("Ошибка.")
        return

    start = datetime(
        callback_data.year,
        callback_data.month,
        callback_data.day,
        callback_data.hour,
        callback_data.minute,
        tzinfo=TZ,
    )
    await state.update_data(
        start_iso=start.isoformat(),
        hour=callback_data.hour,
        minute=callback_data.minute,
    )
    await state.set_state(BookingStates.confirming)

    from aiogram.utils.keyboard import InlineKeyboardBuilder

    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data="booking_confirm_yes")
    builder.button(text="❌ Отмена", callback_data="booking_confirm_no")
    builder.adjust(2)

    date_str = start.strftime("%d.%m.%Y")
    time_str = start.strftime("%H:%M")

    await callback.message.edit_text(
        f"📋 <b>Подтверждение записи</b>\n\n"
        f"💅 Услуга: <b>{service.title}</b>\n"
        f"📅 Дата: <b>{date_str}</b>\n"
        f"⏰ Время: <b>{time_str}</b>\n"
        f"💶 Стоимость: <b>{service.price}€</b>\n\n"
        f"Всё верно?",
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "booking_confirm_yes", BookingStates.confirming)
async def booking_confirmed(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
) -> None:
    data = await state.get_data()
    service = await ServiceRepository(session).get_by_id(data["service_id"])
    if not service:
        await callback.answer("Ошибка.")
        return

    start = datetime.fromisoformat(data["start_iso"])

    svc = BookingService(
        booking_repo=BookingRepository(session),
        settings_repo=SettingsRepository(session),
        blocked_slot_repo=BlockedSlotRepository(session),
    )
    booking = await svc.create_booking(
        user_id=db_user.id,
        service=service,
        start=start,
    )

    await state.clear()
    date_str = start.strftime("%d.%m.%Y")
    time_str = start.strftime("%H:%M")

    await callback.message.edit_text(
        f"✅ <b>Вы записаны!</b>\n\n"
        f"💅 Услуга: <b>{service.title}</b>\n"
        f"📅 Дата: <b>{date_str}</b>\n"
        f"⏰ Время: <b>{time_str}</b>\n\n"
        f"Ждём вас! 💖 Напоминание придёт за 24 часа и за 2 часа до визита.",
        parse_mode="HTML",
    )
    await callback.answer()

    # Notify admin
    from app.config import settings as cfg

    for admin_id in cfg.admin_ids:
        try:
            await callback.bot.send_message(
                chat_id=admin_id,
                text=(
                    f"📬 <b>Новая запись!</b>\n\n"
                    f"👤 Клиент: {db_user.display_name()}\n"
                    f"💅 Услуга: {service.title}\n"
                    f"📅 {date_str} в {time_str}"
                ),
                parse_mode="HTML",
            )
        except Exception:
            pass


@router.callback_query(F.data == "booking_confirm_no", BookingStates.confirming)
async def booking_cancelled_by_user(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("❌ Запись отменена. Возвращайтесь, когда будет удобно!")
    await callback.answer()


@router.callback_query(F.data == "cancel_flow")
async def cancel_flow(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Отменено.")
    await callback.answer()
