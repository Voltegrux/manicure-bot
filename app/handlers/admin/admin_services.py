from decimal import Decimal, InvalidOperation

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.filters import IsAdmin
from app.keyboards.admin_kb import (
    AdminServiceCallback,
    AdminServiceEditCallback,
    admin_service_detail_keyboard,
    admin_service_edit_keyboard,
    admin_services_keyboard,
)
from app.models.service import Service
from app.repositories.service_repository import ServiceRepository
from app.states.admin_states import AdminServiceStates

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(F.text == "💅 Услуги")
async def admin_services_list(message: Message, session: AsyncSession) -> None:
    repo = ServiceRepository(session)
    services = await repo.get_all()
    services = list(services)
    if not services:
        from aiogram.utils.keyboard import InlineKeyboardBuilder

        builder = InlineKeyboardBuilder()
        builder.button(text="➕ Добавить услугу", callback_data="adm_svc_add")
        await message.answer("Услуг пока нет.", reply_markup=builder.as_markup())
        return
    await message.answer("💅 <b>Услуги</b>:", reply_markup=admin_services_keyboard(services), parse_mode="HTML")


@router.callback_query(F.data == "adm_svc_list")
async def admin_services_back(callback: CallbackQuery, session: AsyncSession) -> None:
    repo = ServiceRepository(session)
    services = list(await repo.get_all())
    await callback.message.edit_text(
        "💅 <b>Услуги</b>:",
        reply_markup=admin_services_keyboard(services),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(AdminServiceCallback.filter(F.action == "view"))
async def admin_service_view(
    callback: CallbackQuery,
    callback_data: AdminServiceCallback,
    session: AsyncSession,
) -> None:
    repo = ServiceRepository(session)
    svc = await repo.get_by_id(callback_data.service_id)
    if not svc:
        await callback.answer("Услуга не найдена.")
        return
    duration_str = f"{svc.duration_minutes} мин"
    status = "✅ Активна" if svc.is_active else "❌ Скрыта"
    text = (
        f"<b>{svc.title}</b>\n\n"
        f"💶 Цена: {svc.price}€\n"
        f"⏱ Длительность: {duration_str}\n"
        f"📝 Описание: {svc.description or '—'}\n"
        f"Статус: {status}"
    )
    await callback.message.edit_text(
        text,
        reply_markup=admin_service_detail_keyboard(svc.id, svc.is_active),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(AdminServiceCallback.filter(F.action == "toggle"))
async def admin_service_toggle(
    callback: CallbackQuery,
    callback_data: AdminServiceCallback,
    session: AsyncSession,
) -> None:
    repo = ServiceRepository(session)
    svc = await repo.get_by_id(callback_data.service_id)
    if not svc:
        await callback.answer("Услуга не найдена.")
        return
    svc.is_active = not svc.is_active
    await repo.save(svc)
    state_text = "активирована ✅" if svc.is_active else "скрыта ❌"
    await callback.answer(f"Услуга {state_text}", show_alert=True)
    await callback.message.edit_reply_markup(
        reply_markup=admin_service_detail_keyboard(svc.id, svc.is_active)
    )


@router.callback_query(AdminServiceCallback.filter(F.action == "delete"))
async def admin_service_delete(
    callback: CallbackQuery,
    callback_data: AdminServiceCallback,
    session: AsyncSession,
) -> None:
    from app.keyboards.admin_kb import confirm_keyboard

    await callback.message.edit_text(
        "Вы уверены, что хотите удалить услугу?",
        reply_markup=confirm_keyboard(
            confirm_data=f"adm_svc_del_yes:{callback_data.service_id}",
            cancel_data="adm_svc_list",
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_svc_del_yes:"))
async def admin_service_delete_confirm(callback: CallbackQuery, session: AsyncSession) -> None:
    service_id = int(callback.data.split(":")[1])
    repo = ServiceRepository(session)
    svc = await repo.get_by_id(service_id)
    if svc:
        await repo.delete(svc)
    services = list(await repo.get_all())
    await callback.message.edit_text(
        "✅ Услуга удалена.\n\n💅 <b>Услуги</b>:",
        reply_markup=admin_services_keyboard(services),
        parse_mode="HTML",
    )
    await callback.answer()


# ── Edit service flow ────────────────────────────────────────────────────────

@router.callback_query(AdminServiceCallback.filter(F.action == "edit"))
async def admin_service_edit_menu(
    callback: CallbackQuery,
    callback_data: AdminServiceCallback,
    session: AsyncSession,
) -> None:
    svc = await ServiceRepository(session).get_by_id(callback_data.service_id)
    if not svc:
        await callback.answer("Услуга не найдена.")
        return
    await callback.message.edit_text(
        f"✏️ <b>Редактировать: {svc.title}</b>\n\nЧто изменить?",
        reply_markup=admin_service_edit_keyboard(svc.id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(AdminServiceEditCallback.filter())
async def admin_service_edit_field_chosen(
    callback: CallbackQuery,
    callback_data: AdminServiceEditCallback,
    state: FSMContext,
) -> None:
    field_labels = {
        "title":       "название",
        "description": "описание (или «-» чтобы очистить)",
        "duration":    "длительность в минутах",
        "price":       "цену в евро",
    }
    await state.set_state(AdminServiceStates.editing_field)
    await state.update_data(edit_service_id=callback_data.service_id, edit_field=callback_data.field)
    await callback.message.edit_text(f"Введите новое {field_labels[callback_data.field]}:")
    await callback.answer()


@router.message(AdminServiceStates.editing_field)
async def admin_service_edit_save(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    data = await state.get_data()
    service_id: int = data["edit_service_id"]
    field: str = data["edit_field"]

    repo = ServiceRepository(session)
    svc = await repo.get_by_id(service_id)
    if not svc:
        await state.clear()
        await message.answer("❌ Услуга не найдена.")
        return

    value = message.text.strip()

    if field == "title":
        svc.title = value
    elif field == "description":
        svc.description = None if value == "-" else value
    elif field == "duration":
        if not value.isdigit() or int(value) <= 0:
            await message.answer("Введите целое положительное число (минуты):")
            return
        svc.duration_minutes = int(value)
    elif field == "price":
        try:
            svc.price = Decimal(value.replace(",", "."))
        except InvalidOperation:
            await message.answer("Введите корректную цену (например, 35 или 35.50):")
            return

    await repo.save(svc)
    await state.clear()

    status = "✅ Активна" if svc.is_active else "❌ Скрыта"
    await message.answer(
        f"✅ <b>Сохранено!</b>\n\n"
        f"<b>{svc.title}</b>\n"
        f"💶 {svc.price}€ · ⏱ {svc.duration_minutes} мин\n"
        f"Статус: {status}",
        reply_markup=admin_service_detail_keyboard(svc.id, svc.is_active),
        parse_mode="HTML",
    )


# ── Add service flow ────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm_svc_add")
async def admin_service_add_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminServiceStates.entering_title)
    await callback.message.answer("Введите название услуги:")
    await callback.answer()


@router.message(AdminServiceStates.entering_title)
async def admin_service_title(message: Message, state: FSMContext) -> None:
    await state.update_data(title=message.text.strip())
    await state.set_state(AdminServiceStates.entering_description)
    await message.answer("Введите описание (или отправьте «-» чтобы пропустить):")


@router.message(AdminServiceStates.entering_description)
async def admin_service_description(message: Message, state: FSMContext) -> None:
    text = message.text.strip()
    await state.update_data(description=None if text == "-" else text)
    await state.set_state(AdminServiceStates.entering_duration)
    await message.answer("Введите длительность в минутах (например, 60):")


@router.message(AdminServiceStates.entering_duration)
async def admin_service_duration(message: Message, state: FSMContext) -> None:
    if not message.text.strip().isdigit():
        await message.answer("Введите число (минуты):")
        return
    await state.update_data(duration_minutes=int(message.text.strip()))
    await state.set_state(AdminServiceStates.entering_price)
    await message.answer("Введите цену в евро (например, 35):")


@router.message(AdminServiceStates.entering_price)
async def admin_service_price(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        price = Decimal(message.text.strip().replace(",", "."))
    except InvalidOperation:
        await message.answer("Введите корректную цену:")
        return

    data = await state.get_data()
    repo = ServiceRepository(session)
    svc = Service(
        title=data["title"],
        description=data.get("description"),
        duration_minutes=data["duration_minutes"],
        price=price,
        is_active=True,
    )
    await repo.save(svc)
    await state.clear()
    await message.answer(f"✅ Услуга «{svc.title}» добавлена!")
