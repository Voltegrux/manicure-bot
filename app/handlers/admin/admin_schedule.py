import json
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.filters import IsAdmin
from app.keyboards.admin_kb import AdminBlockedSlotCallback, admin_schedule_keyboard
from app.models.blocked_slot import BlockedSlot
from app.repositories.blocked_slot_repository import BlockedSlotRepository
from app.repositories.settings_repository import SettingsRepository
from app.states.admin_states import AdminScheduleStates

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

TZ = timezone.utc

WEEKDAY_NAMES = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


@router.message(F.text == "⚙️ Настройки")
async def admin_schedule_menu(message: Message) -> None:
    await message.answer(
        "⚙️ <b>Настройки расписания</b>:",
        reply_markup=admin_schedule_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm_sch_block")
async def admin_block_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminScheduleStates.entering_block_start)
    await callback.message.answer(
        "Введите дату и время начала блокировки в формате:\n<code>ДД.ММ.ГГГГ ЧЧ:ММ</code>\nНапример: <code>25.06.2026 10:00</code>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminScheduleStates.entering_block_start)
async def admin_block_start_time(message: Message, state: FSMContext) -> None:
    try:
        dt = datetime.strptime(message.text.strip(), "%d.%m.%Y %H:%M").replace(tzinfo=TZ)
    except ValueError:
        await message.answer("Неверный формат. Попробуйте ещё раз (ДД.ММ.ГГГГ ЧЧ:ММ):")
        return
    await state.update_data(block_start=dt.isoformat())
    await state.set_state(AdminScheduleStates.entering_block_end)
    await message.answer("Введите дату и время конца блокировки (ДД.ММ.ГГГГ ЧЧ:ММ):")


@router.message(AdminScheduleStates.entering_block_end)
async def admin_block_end_time(message: Message, state: FSMContext) -> None:
    try:
        dt = datetime.strptime(message.text.strip(), "%d.%m.%Y %H:%M").replace(tzinfo=TZ)
    except ValueError:
        await message.answer("Неверный формат. Попробуйте ещё раз (ДД.ММ.ГГГГ ЧЧ:ММ):")
        return
    await state.update_data(block_end=dt.isoformat())
    await state.set_state(AdminScheduleStates.entering_block_reason)
    await message.answer("Укажите причину (или «-» чтобы пропустить):")


@router.message(AdminScheduleStates.entering_block_reason)
async def admin_block_reason(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    reason = None if message.text.strip() == "-" else message.text.strip()
    repo = BlockedSlotRepository(session)
    slot = BlockedSlot(
        start_time=datetime.fromisoformat(data["block_start"]),
        end_time=datetime.fromisoformat(data["block_end"]),
        reason=reason,
    )
    await repo.save(slot)
    await state.clear()
    start_str = slot.start_time.strftime("%d.%m.%Y %H:%M")
    end_str = slot.end_time.strftime("%d.%m.%Y %H:%M")
    await message.answer(
        f"✅ Время заблокировано:\n📅 {start_str} — {end_str}"
        + (f"\n📌 Причина: {reason}" if reason else "")
    )


@router.callback_query(F.data == "adm_sch_list_blocks")
async def admin_list_blocks(callback: CallbackQuery, session: AsyncSession) -> None:
    now = datetime.now(TZ)
    repo = BlockedSlotRepository(session)
    slots = await repo.get_upcoming(now)
    await callback.answer()
    if not slots:
        await callback.message.answer("Нет активных блокировок.")
        return
    for slot in slots:
        start_str = slot.start_time.strftime("%d.%m.%Y %H:%M")
        end_str = slot.end_time.strftime("%d.%m.%Y %H:%M")
        text = f"🚫 {start_str} — {end_str}"
        if slot.reason:
            text += f"\n📌 {slot.reason}"
        from aiogram.utils.keyboard import InlineKeyboardBuilder

        builder = InlineKeyboardBuilder()
        builder.button(
            text="🗑 Удалить",
            callback_data=AdminBlockedSlotCallback(action="delete", slot_id=slot.id).pack(),
        )
        await callback.message.answer(text, reply_markup=builder.as_markup())


@router.callback_query(AdminBlockedSlotCallback.filter(F.action == "delete"))
async def admin_delete_block(
    callback: CallbackQuery,
    callback_data: AdminBlockedSlotCallback,
    session: AsyncSession,
) -> None:
    repo = BlockedSlotRepository(session)
    slot = await repo.get_by_id(callback_data.slot_id)
    if slot:
        await repo.delete(slot)
        await callback.message.delete()
        await callback.answer("✅ Блокировка удалена.")
    else:
        await callback.answer("Блокировка не найдена.")


@router.callback_query(F.data == "adm_sch_hours")
async def admin_set_hours_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminScheduleStates.setting_work_hours)
    await callback.message.answer(
        "Введите рабочие часы в формате <code>ЧЧ:ММ-ЧЧ:ММ</code>\nНапример: <code>09:00-18:00</code>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminScheduleStates.setting_work_hours)
async def admin_set_hours(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        parts = message.text.strip().split("-")
        start_parts = parts[0].split(":")
        end_parts = parts[1].split(":")
        sh, sm = int(start_parts[0]), int(start_parts[1])
        eh, em = int(end_parts[0]), int(end_parts[1])
    except (ValueError, IndexError):
        await message.answer("Неверный формат. Введите как ЧЧ:ММ-ЧЧ:ММ:")
        return

    repo = SettingsRepository(session)
    await repo.set_value("work_start_hour", str(sh))
    await repo.set_value("work_start_minute", str(sm))
    await repo.set_value("work_end_hour", str(eh))
    await repo.set_value("work_end_minute", str(em))
    await state.clear()
    await message.answer(f"✅ Рабочие часы установлены: {sh:02d}:{sm:02d} — {eh:02d}:{em:02d}")


@router.callback_query(F.data == "adm_sch_days")
async def admin_set_days_prompt(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    repo = SettingsRepository(session)
    raw = await repo.get_value("working_days")
    current = json.loads(raw) if raw else [0, 1, 2, 3, 4, 5]
    current_str = ", ".join(WEEKDAY_NAMES[i] for i in current)
    await state.set_state(AdminScheduleStates.setting_work_days)
    await callback.message.answer(
        f"Текущие рабочие дни: <b>{current_str}</b>\n\n"
        "Введите рабочие дни через запятую (0=Пн, 1=Вт, 2=Ср, 3=Чт, 4=Пт, 5=Сб, 6=Вс)\n"
        "Например: <code>0,1,2,3,4,5</code>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminScheduleStates.setting_work_days)
async def admin_set_days(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        days = [int(x.strip()) for x in message.text.strip().split(",")]
        if not all(0 <= d <= 6 for d in days):
            raise ValueError
    except ValueError:
        await message.answer("Неверный формат. Введите числа от 0 до 6 через запятую:")
        return

    repo = SettingsRepository(session)
    await repo.set_value("working_days", json.dumps(days))
    await state.clear()
    days_str = ", ".join(WEEKDAY_NAMES[d] for d in days)
    await message.answer(f"✅ Рабочие дни: {days_str}")
