from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.portfolio import Portfolio, PortfolioCategory
from app.repositories.base import BaseRepository


class PortfolioRepository(BaseRepository[Portfolio]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Portfolio)

    async def get_by_category(self, category: PortfolioCategory) -> list[Portfolio]:
        result = await self.session.execute(
            select(Portfolio)
            .where(Portfolio.category == category.value)
            .order_by(Portfolio.created_at.desc())
        )
        return list(result.scalars().all())
