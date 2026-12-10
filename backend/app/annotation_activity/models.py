from datetime import datetime
from typing import ClassVar
from uuid import UUID

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AnnotationActivity(Base):
    __tablename__ = "annotation_activity"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "annotation"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    device_id: Mapped[int] = mapped_column(BigInteger)
    annotator_id: Mapped[int] = mapped_column(BigInteger)
    project_id: Mapped[UUID | None] = mapped_column(Uuid)
    assignment_id: Mapped[int] = mapped_column(BigInteger)
    file_id: Mapped[int] = mapped_column(BigInteger)
    lease_generation: Mapped[int] = mapped_column(BigInteger)
    version: Mapped[int] = mapped_column(BigInteger)
    event_type: Mapped[str] = mapped_column(String(20))
    checksum: Mapped[str] = mapped_column(String(64))
    event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    ready: Mapped[bool] = mapped_column(Boolean)
    annotation_metadata: Mapped[dict] = mapped_column(JSON)
