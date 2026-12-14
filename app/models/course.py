from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Course(Base):
    __tablename__ = "courses"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "course_code",
            name="uq_user_course_code"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    course_code: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    course_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    credit_hours: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    semester: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    instructor: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
