from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, new_id, utc_now


class Nudge(Base):
    __tablename__ = "nudges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    stage: Mapped[str] = mapped_column(String(16))  # browsing, cart or checkout
    site: Mapped[str] = mapped_column(String(200))
    page_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    cart_total_cents: Mapped[int] = mapped_column(Integer)
    context: Mapped[dict] = mapped_column(JSON)  # the facts we sent the LLM
    headline: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16))  # info, caution or warning
    model: Mapped[str] = mapped_column(String(64))  # "groq:<model>", "template" or "mock"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    # null until the extension reports back
    outcome: Mapped[str | None] = mapped_column(String(16), nullable=True)
    outcome_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
