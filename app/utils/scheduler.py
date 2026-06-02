import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from aiogram import Bot
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from app.repositories.booking_repository import BookingRepository
from app.services.notification_service import request_reviews, send_reminders

logger = logging.getLogger(__name__)


async def _reminder_job(bot: Bot, session_factory: async_sessionmaker[AsyncSession]) -> None:
    try:
        async with session_factory() as session:
            async with session.begin():
                repo = BookingRepository(session)
                await send_reminders(bot, repo)
                await request_reviews(bot, repo)
    except Exception:
        logger.exception("Error in reminder job")


def create_scheduler(bot: Bot, session_factory: async_sessionmaker[AsyncSession]) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _reminder_job,
        trigger=IntervalTrigger(minutes=10),
        args=[bot, session_factory],
        id="reminders",
        replace_existing=True,
    )
    return scheduler
