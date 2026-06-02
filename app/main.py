import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.config import settings
from app.database.session import async_session_factory, engine
from app.handlers.about import router as about_router
from app.handlers.admin.admin_bookings import router as admin_bookings_router
from app.handlers.admin.admin_broadcast import router as admin_broadcast_router
from app.handlers.admin.admin_main import router as admin_main_router
from app.handlers.admin.admin_portfolio import router as admin_portfolio_router
from app.handlers.admin.admin_schedule import router as admin_schedule_router
from app.handlers.admin.admin_services import router as admin_services_router
from app.handlers.admin.admin_stats import router as admin_stats_router
from app.handlers.booking import router as booking_router
from app.handlers.contacts import router as contacts_router
from app.handlers.my_bookings import router as my_bookings_router
from app.handlers.portfolio import router as portfolio_router
from app.handlers.reviews import router as reviews_router
from app.handlers.services_handler import router as services_router
from app.handlers.start import router as start_router
from app.middlewares.db_middleware import DatabaseMiddleware
from app.middlewares.user_middleware import UserMiddleware
from app.utils.scheduler import create_scheduler

os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


async def init_db() -> None:
    use_sqlite = "sqlite" in settings.DATABASE_URL
    if use_sqlite:
        import app.models  # noqa: F401 — регистрирует все модели в Base.metadata
        from app.database.base import Base

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("SQLite database initialized.")
    else:
        from alembic import command
        from alembic.config import Config

        alembic_cfg = Config("alembic.ini")
        await asyncio.to_thread(command.upgrade, alembic_cfg, "head")
        logger.info("PostgreSQL migrations applied.")


async def build_storage():
    redis_url = settings.REDIS_URL
    if not redis_url:
        logger.info("REDIS_URL not set — using MemoryStorage.")
        return MemoryStorage()
    try:
        from aiogram.fsm.storage.redis import RedisStorage
        import redis.asyncio as aioredis

        client = aioredis.from_url(redis_url, socket_connect_timeout=2)
        await client.ping()
        await client.aclose()
        logger.info("Redis connected — using RedisStorage.")
        return RedisStorage.from_url(redis_url)
    except Exception as exc:
        logger.warning("Redis unavailable (%s) — falling back to MemoryStorage.", exc)
        return MemoryStorage()


async def main() -> None:
    logger.info("Starting manicure bot...")

    await init_db()

    storage = await build_storage()
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=storage)

    dp.update.middleware(DatabaseMiddleware(async_session_factory))
    dp.update.middleware(UserMiddleware())

    # Admin routers first (IsAdmin filter takes priority)
    dp.include_router(admin_main_router)
    dp.include_router(admin_stats_router)
    dp.include_router(admin_bookings_router)
    dp.include_router(admin_services_router)
    dp.include_router(admin_portfolio_router)
    dp.include_router(admin_schedule_router)
    dp.include_router(admin_broadcast_router)

    # Client routers
    dp.include_router(start_router)
    dp.include_router(about_router)
    dp.include_router(contacts_router)
    dp.include_router(services_router)
    dp.include_router(portfolio_router)
    dp.include_router(booking_router)
    dp.include_router(my_bookings_router)
    dp.include_router(reviews_router)

    scheduler = create_scheduler(bot, async_session_factory)
    scheduler.start()
    logger.info("Scheduler started.")

    if not settings.admin_ids:
        logger.warning("No ADMIN_IDS configured! Set ADMIN_IDS in .env")

    try:
        logger.info("Bot is running. Press Ctrl+C to stop.")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        scheduler.shutdown()
        await engine.dispose()
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    asyncio.run(main())
