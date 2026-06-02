from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.keyboards.client_kb import RatingCallback, ReviewTextCallback, review_text_keyboard
from app.models.review import Review
from app.models.user import User
from app.repositories.booking_repository import BookingRepository
from app.repositories.review_repository import ReviewRepository
from app.states.booking_states import ReviewStates

router = Router()


@router.callback_query(RatingCallback.filter())
async def rating_received(
    callback: CallbackQuery,
    callback_data: RatingCallback,
    state: FSMContext,
    db_user: User,
) -> None:
    stars = "⭐" * callback_data.rating
    await state.set_state(ReviewStates.waiting_text)
    await state.update_data(booking_id=callback_data.booking_id, rating=callback_data.rating)

    await callback.message.edit_text(
        f"Оценка: {stars}\n\nХотите оставить текстовый отзыв? Напишите его или нажмите «Пропустить».",
        reply_markup=review_text_keyboard(callback_data.booking_id, callback_data.rating),
    )
    await callback.answer()


@router.message(ReviewStates.waiting_text, F.text)
async def review_text_received(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
) -> None:
    data = await state.get_data()
    await _save_review(session, data["booking_id"], db_user.id, data["rating"], message.text)
    await state.clear()
    await message.answer("🌸 Спасибо за ваш отзыв!")


@router.callback_query(ReviewTextCallback.filter(F.skip == True))  # noqa: E712
async def review_skip(
    callback: CallbackQuery,
    callback_data: ReviewTextCallback,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
) -> None:
    await _save_review(session, callback_data.booking_id, db_user.id, callback_data.rating, None)
    await state.clear()
    await callback.message.edit_text("🌸 Спасибо! Будем рады видеть вас снова.")
    await callback.answer()


@router.message(ReviewStates.waiting_text)
async def review_wrong_input(message: Message) -> None:
    await message.answer("Пожалуйста, напишите текстовый отзыв или нажмите «Пропустить».")


async def _save_review(
    session: AsyncSession,
    booking_id: int,
    user_id: int,
    rating: int,
    text: str | None,
) -> None:
    review_repo = ReviewRepository(session)
    existing = await review_repo.get_by_booking(booking_id)
    if existing:
        return
    review = Review(booking_id=booking_id, user_id=user_id, rating=rating, text=text)
    await review_repo.save(review)
