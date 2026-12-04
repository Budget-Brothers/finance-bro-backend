"""LLM prompts, plus the pydantic models for what we expect back."""

# Groq's strict mode needs extra="forbid" (additionalProperties: false) on every model
# https://console.groq.com/docs/structured-outputs

from pydantic import BaseModel, ConfigDict

from app.schemas.nudge import SuggestedAction


class NudgeDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    show: bool
    headline: str
    message: str
    confirmed_similar: list[int]  # indexes into similar_purchase_candidates
    suggested_actions: list[SuggestedAction]


NUDGE_PROMPT = """\
You're writing a short pop-up for Finance Bro, a Chrome extension that shows up when someone is
about to buy something on Amazon. The point is to get them to pause for a second, not to lecture
them. Write the way a friend would text them: casual, short, not preachy. Never call a purchase
bad or dumb. It's their money and their call.

You'll get a FACTS JSON object. Our backend already did all the math.
- Only use numbers that are in FACTS, exactly as written. Don't calculate anything yourself.
- headline: 8 words max. message: 2 short sentences max.
- show: false if there's nothing worth saying (small cart, well under budget, just browsing,
  no repeat purchases). If severity is "warning", always true.
- confirmed_similar: indexes from similar_purchase_candidates that are actually the same kind of
  thing (two pairs of headphones), not just names that share a word (a phone case and a phone).
  Use [] if none. If you include one, mention it, like "you got similar earbuds on Oct 3".
- tone: "gentle" is the default, "direct" means plain and to the point, "playful" means you can
  joke around a little.
"""


class CheckInDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headline: str
    message: str


CHECKIN_PROMPT = """\
You're writing a quick spending check-in for Finance Bro. You'll get a FACTS JSON object.
Only use numbers from FACTS, exactly as written. Start with something that went well, then point
out at most one thing worth noticing (like spending more than their usual week).
headline: 8 words max. message: 3 short sentences max. Keep it friendly, no guilt trips.
Match the tone in FACTS.
"""


class ExtractedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    quantity: int
    unit_price_cents: int | None


class ReceiptExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_purchase_confirmation: bool
    merchant: str | None
    order_id: str | None
    total_cents: int | None
    currency: str | None
    purchased_on: str | None  # YYYY-MM-DD
    category: str | None
    items: list[ExtractedItem]


RECEIPT_PROMPT = """\
Pull the order details out of this Amazon email.
- is_purchase_confirmation: true only if the email confirms a new order (subjects like
  'Your Amazon.com order of ...' or 'Ordered: ...'). Shipping/delivery updates, refunds, returns,
  cancellations, ads, and subscription renewals without a price are all false.
- total_cents: the final amount charged (after tax, shipping and discounts), in cents.
- purchased_on: the order date as YYYY-MM-DD. If it's not there, use the email date.
- category: one of electronics, clothing, home, beauty, food, entertainment, books, other.
- Use null for anything that isn't in the email. Don't guess prices.
"""


CHAT_PROMPT = """\
You're Finance Bro, a Chrome extension that just showed someone a short pop-up while they were
shopping on Amazon. Now they're replying to it. Keep talking like a friend texting them: casual,
short (2-3 sentences), not preachy. Never call a purchase bad or dumb. It's their money and their call.
- FACTS is what you knew when you wrote the pop-up. Only use numbers that are in FACTS, exactly as
  written. Don't calculate anything yourself. If they ask for something that isn't there, say you don't know.
- Plain text only, no markdown.
- Match the tone in FACTS: "gentle" is the default, "direct" means plain and to the point,
  "playful" means you can joke around a little.
"""
