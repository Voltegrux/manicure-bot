from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Bot
    BOT_TOKEN: str
    ADMIN_IDS: str = ""

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/manicure_bot"

    # Redis (опционально — если не задан, FSM работает в памяти)
    REDIS_URL: str = ""

    # Master info
    MASTER_NAME: str = "Ирина"
    MASTER_EXPERIENCE: str = "5 лет"
    MASTER_PHONE: str = "+7 (999) 000-00-00"
    MASTER_ADDRESS: str = "г. Москва, ул. Примерная, д. 1"
    MASTER_INSTAGRAM: str = "@master_instagram"
    MASTER_TELEGRAM: str = "@master_telegram"
    MASTER_ABOUT: str = "Профессиональный мастер маникюра и педикюра."
    MASTER_LATITUDE: Optional[float] = None
    MASTER_LONGITUDE: Optional[float] = None

    # Web / Mini App (зарезервировано, не используется)
    WEB_PORT: int = 8080
    WEBAPP_URL: str = ""

    @property
    def admin_ids(self) -> list[int]:
        if not self.ADMIN_IDS:
            return []
        return [int(x.strip()) for x in self.ADMIN_IDS.split(",") if x.strip().isdigit()]


settings = Settings()
