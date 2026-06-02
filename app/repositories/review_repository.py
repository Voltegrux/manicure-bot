from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.review import Review
from app.repositories.base import BaseRepository


class ReviewRepository(BaseRepository[Review]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Review)

    async def get_by_booking(self, booking_id: int) -> Review | None:
        result = await self.session.execute(
            select(Review).where(Review.booking_id == booking_id)
        )
        return result.scalar_one_or_none()

    async def get_all_visible(self, limit: int = 20) -> list[Review]:
        result = await self.session.execute(
            select(Review).order_by(Review.created_at.desc()).limit(limit)
        )
        return list(result.scalars().all())
