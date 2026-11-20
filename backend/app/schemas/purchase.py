from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PurchaseItemIn(BaseModel):
    name: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1)
    unit_price_cents: int | None = Field(default=None, ge=0)


class PurchaseItemOut(PurchaseItemIn):
    model_config = ConfigDict(from_attributes=True)


class PurchaseCreate(BaseModel):
    source: Literal["extension", "manual"] = "extension"
    source_ref: str | None = None  # order number, used to skip duplicates
    merchant: str = Field(min_length=1)
    total_cents: int = Field(ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    purchased_on: date
    category: str | None = None
    items: list[PurchaseItemIn] = []


class PurchaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source: Literal["gmail", "extension", "manual"]
    source_ref: str | None
    merchant: str
    total_cents: int
    currency: str
    purchased_on: date
    category: str | None
    items: list[PurchaseItemOut]
