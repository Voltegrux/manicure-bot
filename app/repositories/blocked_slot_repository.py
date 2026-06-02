from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.blocked_slot import BlockedSlot
from app.repositories.base import BaseRepository


class BlockedSlotRepository(BaseRepository[BlockedSlot]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, BlockedSlot)

    async def get_for_range(self, start: datetime, end: datetime) -> list[BlockedSlot]:
        result = await self.session.execute(
            select(BlockedSlot).where(
                BlockedSlot.start_time < end,
                BlockedSlot.end_time > start,
            )
        )
        return list(result.scalars().all())

    async def has_overlap(self, start: datetime, end: datetime) -> bool:
        result = await self.session.execute(
            select(BlockedSlot).where(
                BlockedSlot.start_time < end,
                BlockedSlot.end_time > start,
            )
        )
        return result.scalar_one_or_none() is not None

    async def get_upcoming(self, now: datetime) -> list[BlockedSlot]:
        result = await self.session.execute(
            select(BlockedSlot)
            .where(BlockedSlot.end_time > now)
            .order_by(BlockedSlot.start_time)
        )
        return list(result.scalars().all())
