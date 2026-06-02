import enum
from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.database.base import Base


class PortfolioCategory(str, enum.Enum):
    MANICURE = "manicure"
    PEDICURE = "pedicure"
    DESIGN = "design"
    EXTENSION = "extension"

    @classmethod
    def display(cls, value: "PortfolioCategory") -> str:
        labels = {
            cls.MANICURE: "Маникюр",
            cls.PEDICURE: "Педикюр",
            cls.DESIGN: "Дизайн",
            cls.EXTENSION: "Наращивание",
        }
        return labels.get(value, value.value)


class Portfolio(Base):
    __tablename__ = "portfolio"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Store as string — works on both SQLite and PostgreSQL
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    photo_file_id: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
