from typing import Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, Field, field_validator


class UserCreated(BaseModel):
    user_id: str
    api_token: str  # send this as "Authorization: Bearer <token>"


class SettingsUpdate(BaseModel):
    # only fields you send get changed. 0 turns a budget off
    weekly_budget_cents: int | None = Field(default=None, ge=0)
    monthly_budget_cents: int | None = Field(default=None, ge=0)
    daily_budget_cents: int | None = Field(default=None, ge=0)
    timezone: str | None = None
    tone: Literal["gentle", "direct", "playful"] | None = None
    theme_color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    nudges_enabled: bool | None = None

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, tz):
        # a typo here would make ZoneInfo blow up on every budget request later
        if tz is not None and tz not in available_timezones():
            raise ValueError("unknown timezone, use one like America/New_York")
        return tz


class SettingsOut(BaseModel):
    weekly_budget_cents: int
    monthly_budget_cents: int
    daily_budget_cents: int | None
    timezone: str
    tone: str
    theme_color: str
    nudges_enabled: bool
    gmail_connected: bool
