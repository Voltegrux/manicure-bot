from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.app_settings import AppSettings
from app.repositories.base import BaseRepository


class SettingsRepository(BaseRepository[AppSettings]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, AppSettings)

    async def get_value(self, key: str) -> str | None:
        result = await self.session.execute(
            select(AppSettings).where(AppSettings.key == key)
        )
        row = result.scalar_one_or_none()
        return row.value if row else None

    async def set_value(self, key: str, value: str) -> None:
        result = await self.session.execute(
            select(AppSettings).where(AppSettings.key == key)
        )
        row = result.scalar_one_or_none()
        if row:
            row.value = value
        else:
            self.session.add(AppSettings(key=key, value=value))
        await self.session.flush()
