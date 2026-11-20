from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.budget import BudgetSummary, DaySpending

Stage = Literal["browsing", "cart", "checkout"]
Severity = Literal["info", "caution", "warning"]
# declined = "You're right, I don't want this", proceeded = "Proceed", dismissed = closed it without picking.
# purchased/abandoned come from the extension noticing they finished checkout or left the cart
Outcome = Literal["declined", "proceeded", "saved_for_later", "dismissed", "purchased", "abandoned"]
SAVED_MONEY_OUTCOMES = {"declined", "abandoned"}
SuggestedAction = Literal["save_for_later", "remove_item", "continue", "set_reminder"]


class CartItem(BaseModel):
    name: str
    price_cents: int = Field(ge=0)
    quantity: int = Field(default=1, ge=1)
    url: str | None = None


class NudgeRequest(BaseModel):
    stage: Stage
    site: str  # e.g. www.amazon.com
    page_url: str | None = None
    cart_items: list[CartItem] = []
    cart_total_cents: int = Field(ge=0)


class ProductPageRequest(BaseModel):
    site: str
    page_url: str | None = None
    product_name: str = Field(min_length=1)
    price_cents: int = Field(ge=0)


class SimilarPurchase(BaseModel):
    cart_item: str
    previous_item: str
    purchased_on: date


class NudgeResponse(BaseModel):
    nudge_id: str
    show: bool  # if false, the extension stays quiet
    severity: Severity
    headline: str
    message: str
    budget_impact: str  # e.g. "This cart ($25.00) uses 18% of the $140.00 you have left..."
    similar_purchases: list[SimilarPurchase] = []
    suggested_actions: list[SuggestedAction] = []
    budget: BudgetSummary
    spending_by_day: list[DaySpending]  # the last 7 days, for the chart


class NudgeOutcomeIn(BaseModel):
    outcome: Outcome


class PastNudge(BaseModel):
    nudge_id: str
    created_at: datetime
    stage: Stage
    site: str
    page_url: str | None
    cart_total_cents: int
    cart_item_names: list[str]
    severity: Severity
    headline: str
    message: str
    outcome: Outcome | None
    outcome_at: datetime | None


class NudgeOutcomeSummary(BaseModel):
    since: date | None  # None means all time
    total_nudges: int
    nudges_without_outcome: int
    count_by_outcome: dict[str, int]
    money_saved_cents: int  # cart totals of declined + abandoned


class TopMerchant(BaseModel):
    merchant: str
    total_cents: int


class CheckIn(BaseModel):
    generated_at: datetime
    headline: str
    message: str
    budget: BudgetSummary
    top_merchants: list[TopMerchant]
