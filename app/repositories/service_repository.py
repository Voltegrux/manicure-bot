from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.service import Service
from app.repositories.base import BaseRepository


class ServiceRepository(BaseRepository[Service]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Service)

    async def get_active(self) -> list[Service]:
        result = await self.session.execute(
            select(Service).where(Service.is_active == True).order_by(Service.title)  # noqa: E712
        )
        return list(result.scalars().all())
