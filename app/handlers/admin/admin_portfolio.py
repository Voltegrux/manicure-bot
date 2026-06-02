from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, PhotoSize
from sqlalchemy.ext.asyncio import AsyncSession

from app.filters import IsAdmin
from app.keyboards.admin_kb import (
    AdminPortfolioCallback,
    admin_photo_keyboard,
    admin_portfolio_cat_keyboard,
)
from app.models.portfolio import Portfolio, PortfolioCategory
from app.repositories.portfolio_repository import PortfolioRepository
from app.states.admin_states import AdminPortfolioStates

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(F.text == "📸 Портфолио")
async def admin_portfolio_menu(message: Message) -> None:
    await message.answer(
        "📸 <b>Портфолио</b>\n\nВыберите категорию для просмотра или добавления:",
        reply_markup=admin_portfolio_cat_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm_pf_cat:"))
async def admin_portfolio_category(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    cat_value = callback.data.split(":")[1]
    category = PortfolioCategory(cat_value)
    repo = PortfolioRepository(session)
    photos = await repo.get_by_category(category)
    cat_label = PortfolioCategory.display(category)

    await callback.answer()

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    add_builder = InlineKeyboardBuilder()
    add_builder.button(text=f"➕ Добавить фото в «{cat_label}»", callback_data=f"adm_pf_add:{cat_value}")

    if not photos:
        await callback.message.answer(
            f"В категории «{cat_label}» нет фото.",
            reply_markup=add_builder.as_markup(),
        )
        return

    await callback.message.answer(
        f"📸 {cat_label} — {len(photos)} фото:\n(нажмите на фото для управления)",
        reply_markup=add_builder.as_markup(),
    )
    for photo in photos:
        caption = photo.description or "—"
        await callback.message.answer_photo(
            photo=photo.photo_file_id,
            caption=caption,
            reply_markup=admin_photo_keyboard(photo.id),
        )


@router.callback_query(F.data.startswith("adm_pf_add:"))
async def admin_portfolio_add_start(callback: CallbackQuery, state: FSMContext) -> None:
    cat_value = callback.data.split(":")[1]
    await state.set_state(AdminPortfolioStates.uploading_photo)
    await state.update_data(category=cat_value)
    await callback.message.answer("Отправьте фото:")
    await callback.answer()


@router.message(AdminPortfolioStates.uploading_photo, F.photo)
async def admin_portfolio_photo_received(message: Message, state: FSMContext) -> None:
    photo: PhotoSize = message.photo[-1]
    await state.update_data(photo_file_id=photo.file_id)
    await state.set_state(AdminPortfolioStates.entering_description)
    await message.answer("Добавьте описание или отправьте «-» чтобы пропустить:")


@router.message(AdminPortfolioStates.entering_description)
async def admin_portfolio_description(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    description = None if message.text.strip() == "-" else message.text.strip()
    repo = PortfolioRepository(session)
    photo = Portfolio(
        category=data["category"],
        photo_file_id=data["photo_file_id"],
        description=description,
    )
    await repo.save(photo)
    await state.clear()
    await message.answer("✅ Фото добавлено в портфолио!")


@router.callback_query(AdminPortfolioCallback.filter(F.action == "delete"))
async def admin_portfolio_delete(
    callback: CallbackQuery,
    callback_data: AdminPortfolioCallback,
    session: AsyncSession,
) -> None:
    repo = PortfolioRepository(session)
    photo = await repo.get_by_id(callback_data.photo_id)
    if photo:
        await repo.delete(photo)
        await callback.message.delete()
        await callback.answer("✅ Фото удалено.")
    else:
        await callback.answer("Фото не найдено.")


@router.callback_query(AdminPortfolioCallback.filter(F.action == "edit_desc"))
async def admin_portfolio_edit_desc_start(
    callback: CallbackQuery,
    callback_data: AdminPortfolioCallback,
    state: FSMContext,
) -> None:
    await state.set_state(AdminPortfolioStates.editing_description)
    await state.update_data(photo_id=callback_data.photo_id)
    await callback.message.answer("Введите новое описание (или «-» для удаления):")
    await callback.answer()


@router.message(AdminPortfolioStates.editing_description)
async def admin_portfolio_edit_desc_save(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    repo = PortfolioRepository(session)
    photo = await repo.get_by_id(data["photo_id"])
    if photo:
        photo.description = None if message.text.strip() == "-" else message.text.strip()
        await repo.save(photo)
    await state.clear()
    await message.answer("✅ Описание обновлено!")
