import json
from datetime import date, datetime, time, timedelta, timezone

from app.models.booking import Booking, BookingStatus
from app.models.service import Service
from app.repositories.blocked_slot_repository import BlockedSlotRepository
from app.repositories.booking_repository import BookingRepository
from app.repositories.settings_repository import SettingsRepository

TZ = timezone.utc


def _ensure_aware(dt: datetime) -> datetime:
    """SQLite хранит datetime без tzinfo — добавляем UTC если нужно."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=TZ)


class BookingService:
    def __init__(
        self,
        booking_repo: BookingRepository,
        settings_repo: SettingsRepository,
        blocked_slot_repo: BlockedSlotRepository,
    ) -> None:
        self.booking_repo = booking_repo
        self.settings_repo = settings_repo
        self.blocked_slot_repo = blocked_slot_repo

    async def _get_working_days(self) -> list[int]:
        raw = await self.settings_repo.get_value("working_days")
        return json.loads(raw) if raw else [0, 1, 2, 3, 4, 5]

    async def _get_work_hours(self) -> tuple[time, time]:
        sh = int(await self.settings_repo.get_value("work_start_hour") or 9)
        sm = int(await self.settings_repo.get_value("work_start_minute") or 0)
        eh = int(await self.settings_repo.get_value("work_end_hour") or 18)
        em = int(await self.settings_repo.get_value("work_end_minute") or 0)
        return time(sh, sm), time(eh, em)

    async def _get_slot_step(self) -> int:
        raw = await self.settings_repo.get_value("slot_step_minutes")
        return int(raw) if raw else 30

    async def is_working_day(self, d: date) -> bool:
        return d.weekday() in await self._get_working_days()

    async def get_available_slots(self, target_date: date, duration_minutes: int) -> list[datetime]:
        now = datetime.now(TZ)
        work_start, work_end = await self._get_work_hours()
        step = await self._get_slot_step()

        day_start = datetime.combine(target_date, work_start, tzinfo=TZ)
        day_end = datetime.combine(target_date, work_end, tzinfo=TZ)

        existing = await self.booking_repo.get_booked_slots_for_day(
            day_start, day_end + timedelta(hours=1)
        )
        blocked = await self.blocked_slot_repo.get_for_range(
            day_start, day_end + timedelta(hours=1)
        )

        slots: list[datetime] = []
        current = day_start
        duration = timedelta(minutes=duration_minutes)

        while current + duration <= day_end:
            slot_end = current + duration
            if current <= now:
                current += timedelta(minutes=step)
                continue

            overlaps = any(
                _ensure_aware(b.start_time) < slot_end and _ensure_aware(b.end_time) > current
                for b in existing
            )
            if not overlaps:
                overlaps = any(
                    _ensure_aware(bl.start_time) < slot_end and _ensure_aware(bl.end_time) > current
                    for bl in blocked
                )

            if not overlaps:
                slots.append(current)
            current += timedelta(minutes=step)

        return slots

    async def get_available_dates(self, service: Service, days_ahead: int = 30) -> list[date]:
        today = date.today()
        working_days = await self._get_working_days()
        available: list[date] = []
        for i in range(1, days_ahead + 1):
            d = today + timedelta(days=i)
            if d.weekday() not in working_days:
                continue
            if await self.get_available_slots(d, service.duration_minutes):
                available.append(d)
        return available

    async def create_booking(self, user_id: int, service: Service, start: datetime) -> Booking:
        end = start + timedelta(minutes=service.duration_minutes)
        booking = Booking(
            user_id=user_id,
            service_id=service.id,
            start_time=start,
            end_time=end,
            status=BookingStatus.CONFIRMED.value,
        )
        return await self.booking_repo.save(booking)

    async def cancel_booking(self, booking: Booking) -> None:
        booking.status = BookingStatus.CANCELLED.value
        await self.booking_repo.save(booking)

    async def complete_booking(self, booking: Booking) -> None:
        booking.status = BookingStatus.COMPLETED.value
        await self.booking_repo.save(booking)
