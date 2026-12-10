from datetime import date, datetime
from typing import ClassVar

from sqlalchemy import JSON, Date, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DailyReport(Base):
    __tablename__ = "daily_reports"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "annotation"}

    report_date: Mapped[date] = mapped_column(Date, primary_key=True)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    payload: Mapped[dict] = mapped_column(JSON)
