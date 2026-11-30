from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class RecoveryRequestModel(Base):
    __tablename__ = "recovery_requests"

    email: Mapped[str] = mapped_column(
        String(255),
        primary_key=True,
    )

    requests: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    window_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    blocked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )