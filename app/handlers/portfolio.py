from aiogram import F, Router
from aiogram.types import CallbackQuery, InputMediaPhoto, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.keyboards.client_kb import PortfolioCatCallback, portfolio_categories
from app.models.portfolio import PortfolioCategory
from app.repositories.portfolio_repository import PortfolioRepository

router = Router()


@router.message(F.text == "📸 Портфолио")
async def portfolio_menu(message: Message) -> None:
    await message.answer(
        "📸 <b>Портфолио</b>\n\nВыберите категорию:",
        reply_markup=portfolio_categories(),
        parse_mode="HTML",
    )


@router.callback_query(PortfolioCatCallback.filter())
async def portfolio_category(
    callback: CallbackQuery,
    callback_data: PortfolioCatCallback,
    session: AsyncSession,
) -> None:
    category = PortfolioCategory(callback_data.category)
    repo = PortfolioRepository(session)
    photos = await repo.get_by_category(category)

    cat_label = PortfolioCategory.display(category)

    await callback.answer()

    if not photos:
        await callback.message.answer(f"В категории «{cat_label}» пока нет фото.")
        return

    # Send up to 10 photos as media group
    batch_size = 10
    for i in range(0, len(photos), batch_size):
        batch = photos[i : i + batch_size]
        media = []
        for j, photo in enumerate(batch):
            caption = None
            if j == 0:
                caption = f"📸 {cat_label}"
            if photo.description:
                caption = photo.description if caption is None else f"{caption}\n{photo.description}"
            media.append(InputMediaPhoto(media=photo.photo_file_id, caption=caption, parse_mode="HTML"))
        await callback.message.answer_media_group(media)
