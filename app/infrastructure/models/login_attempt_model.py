from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class LoginAttemptModel(Base):
    __tablename__ = "login_attempts"

    email: Mapped[str] = mapped_column(
        String(255),
        primary_key=True,
    )

    failures: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    first_failure_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    blocked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )