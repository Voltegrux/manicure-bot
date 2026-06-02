from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

_kwargs: dict = {"echo": False}
if "sqlite" not in settings.DATABASE_URL:
    _kwargs["pool_pre_ping"] = True

engine = create_async_engine(settings.DATABASE_URL, **_kwargs)
async_session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine, expire_on_commit=False, class_=AsyncSession
)
