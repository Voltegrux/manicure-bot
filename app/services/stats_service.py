from datetime import datetime, timedelta, timezone

from app.models.booking import BookingStatus
from app.repositories.booking_repository import BookingRepository
from app.repositories.user_repository import UserRepository

TZ = timezone.utc


class StatsService:
    def __init__(
        self,
        booking_repo: BookingRepository,
        user_repo: UserRepository,
    ) -> None:
        self.booking_repo = booking_repo
        self.user_repo = user_repo

    def _period_range(self, period: str) -> tuple[datetime, datetime]:
        now = datetime.now(TZ)
        if period == "day":
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(days=1)
        elif period == "week":
            start = (now - timedelta(days=now.weekday())).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            end = start + timedelta(weeks=1)
        else:  # month
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            if now.month == 12:
                end = start.replace(year=now.year + 1, month=1)
            else:
                end = start.replace(month=now.month + 1)
        return start, end

    async def get_stats(self, period: str) -> dict:
        start, end = self._period_range(period)
        total_users = await self.user_repo.count_total()
        confirmed = await self.booking_repo.count_by_status(BookingStatus.CONFIRMED, start, end)
        cancelled = await self.booking_repo.count_by_status(BookingStatus.CANCELLED, start, end)
        revenue = await self.booking_repo.get_revenue(start, end)
        popular = await self.booking_repo.get_popular_services(start, end, limit=5)
        return {
            "period": period,
            "start": start,
            "end": end,
            "total_users": total_users,
            "confirmed": confirmed,
            "cancelled": cancelled,
            "revenue": revenue,
            "popular": popular,
        }
