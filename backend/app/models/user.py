from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, new_id, utc_now

# type hints only, a real import here would be circular
if TYPE_CHECKING:
    from app.models.gmail import GmailConnection


class User(Base):
    # one per extension install, no passwords or accounts
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    api_token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    settings: Mapped["UserSettings"] = relationship(back_populates="user", uselist=False,
                                                    cascade="all, delete-orphan")
    gmail: Mapped["GmailConnection | None"] = relationship(back_populates="user", uselist=False,
                                                           cascade="all, delete-orphan")


class UserSettings(Base):
    __tablename__ = "user_settings"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    weekly_budget_cents: Mapped[int] = mapped_column(Integer, default=0)  # 0 means no budget
    monthly_budget_cents: Mapped[int] = mapped_column(Integer, default=0)  # 0 means no budget
    daily_budget_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="America/New_York")
    tone: Mapped[str] = mapped_column(String(16), default="gentle")  # gentle, direct or playful
    theme_color: Mapped[str] = mapped_column(String(16), default="#7C5CFF")
    nudges_enabled: Mapped[bool] = mapped_column(default=True)

    user: Mapped[User] = relationship(back_populates="settings")
