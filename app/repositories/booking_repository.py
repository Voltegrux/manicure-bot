from datetime import datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.booking import Booking, BookingStatus
from app.repositories.base import BaseRepository

_ACTIVE = [BookingStatus.CONFIRMED.value, BookingStatus.PENDING.value]


class BookingRepository(BaseRepository[Booking]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Booking)

    async def get_user_upcoming(self, user_id: int, now: datetime) -> list[Booking]:
        result = await self.session.execute(
            select(Booking)
            .where(
                Booking.user_id == user_id,
                Booking.start_time >= now,
                Booking.status.in_(_ACTIVE),
            )
            .order_by(Booking.start_time)
        )
        return list(result.scalars().all())

    async def get_user_past(self, user_id: int, now: datetime) -> list[Booking]:
        result = await self.session.execute(
            select(Booking)
            .where(Booking.user_id == user_id, Booking.start_time < now)
            .order_by(Booking.start_time.desc())
            .limit(10)
        )
        return list(result.scalars().all())

    async def get_booked_slots_for_day(self, date_start: datetime, date_end: datetime) -> list[Booking]:
        result = await self.session.execute(
            select(Booking).where(
                Booking.start_time >= date_start,
                Booking.start_time < date_end,
                Booking.status.in_(_ACTIVE),
            )
        )
        return list(result.scalars().all())

    async def has_overlap(self, start: datetime, end: datetime, exclude_id: int | None = None) -> bool:
        q = select(Booking).where(
            Booking.status.in_(_ACTIVE),
            Booking.start_time < end,
            Booking.end_time > start,
        )
        if exclude_id:
            q = q.where(Booking.id != exclude_id)
        result = await self.session.execute(q)
        return result.scalar_one_or_none() is not None

    async def get_pending_reminders_24h(self, from_dt: datetime, to_dt: datetime) -> list[Booking]:
        result = await self.session.execute(
            select(Booking).where(
                Booking.status == BookingStatus.CONFIRMED.value,
                Booking.reminder_24h_sent == False,  # noqa: E712
                Booking.start_time >= from_dt,
                Booking.start_time <= to_dt,
            )
        )
        return list(result.scalars().all())

    async def get_pending_reminders_2h(self, from_dt: datetime, to_dt: datetime) -> list[Booking]:
        result = await self.session.execute(
            select(Booking).where(
                Booking.status == BookingStatus.CONFIRMED.value,
                Booking.reminder_2h_sent == False,  # noqa: E712
                Booking.start_time >= from_dt,
                Booking.start_time <= to_dt,
            )
        )
        return list(result.scalars().all())

    async def get_completed_no_review(self, before: datetime) -> list[Booking]:
        result = await self.session.execute(
            select(Booking).where(
                Booking.status.in_([BookingStatus.CONFIRMED.value, BookingStatus.COMPLETED.value]),
                Booking.end_time < before,
                Booking.review_requested == False,  # noqa: E712
            )
        )
        return list(result.scalars().all())

    async def get_by_filter(self, date_start: datetime, date_end: datetime) -> list[Booking]:
        result = await self.session.execute(
            select(Booking)
            .where(Booking.start_time >= date_start, Booking.start_time < date_end)
            .order_by(Booking.start_time)
        )
        return list(result.scalars().all())

    async def count_by_status(self, status: BookingStatus, date_start: datetime, date_end: datetime) -> int:
        result = await self.session.execute(
            select(func.count(Booking.id)).where(
                Booking.status == status.value,
                Booking.start_time >= date_start,
                Booking.start_time < date_end,
            )
        )
        return result.scalar_one()

    async def get_popular_services(self, date_start: datetime, date_end: datetime, limit: int = 5) -> list[tuple[int, str, int]]:
        from sqlalchemy import desc

        from app.models.service import Service

        result = await self.session.execute(
            select(Service.id, Service.title, func.count(Booking.id).label("cnt"))
            .join(Service, Booking.service_id == Service.id)
            .where(
                Booking.status == BookingStatus.CONFIRMED.value,
                Booking.start_time >= date_start,
                Booking.start_time < date_end,
            )
            .group_by(Service.id, Service.title)
            .order_by(desc("cnt"))
            .limit(limit)
        )
        return [(row[0], row[1], row[2]) for row in result.all()]

    async def get_revenue(self, date_start: datetime, date_end: datetime) -> float:
        from app.models.service import Service

        result = await self.session.execute(
            select(func.sum(Service.price))
            .join(Booking, Booking.service_id == Service.id)
            .where(
                Booking.status == BookingStatus.CONFIRMED.value,
                Booking.start_time >= date_start,
                Booking.start_time < date_end,
            )
        )
        val = result.scalar_one_or_none()
        return float(val) if val else 0.0
