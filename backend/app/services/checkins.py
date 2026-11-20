import json
import logging
from datetime import UTC, datetime

from sqlalchemy import func, select

from app.core.config import get_settings
from app.integrations.llm.client import LLMError, ask_llm
from app.integrations.llm.prompts import CHECKIN_PROMPT, CheckInDraft
from app.models import Purchase
from app.schemas.nudge import CheckIn, TopMerchant
from app.services.budget import fmt_dollars, get_budget_summary, remaining_text

logger = logging.getLogger(__name__)

def top_merchants(db, user_id, since):
    total = func.sum(Purchase.total_cents)
    rows = db.execute(
        select(Purchase.merchant, total)
        .where(Purchase.user_id == user_id, Purchase.purchased_on >= since)
        .group_by(Purchase.merchant)
        .order_by(total.desc())
        .limit(3)
    )
    return [TopMerchant(merchant=merchant, total_cents=cents) for merchant, cents in rows]


def plain_message(summary):
    spent = fmt_dollars(summary.spent_this_week_cents)
    budget = fmt_dollars(summary.weekly_budget_cents)
    left = summary.remaining_this_week_cents

    if left is None:
        return f"You've spent {spent} so far this week."
    if left < 0:
        return f"You've spent {spent} this week, {fmt_dollars(-left)} over your {budget} budget."
    return (f"You've spent {spent} of your {budget} budget this week, "
            f"with {fmt_dollars(left)} left for {summary.days_left_in_week} days.")


async def create_checkin(db, user):
    summary = get_budget_summary(db, user)
    merchants = top_merchants(db, user.id, summary.week_started_on)  # this budget week only

    headline = "Your weekly check-in"
    message = plain_message(summary)

    if get_settings().llm_provider != "mock":
        facts = {
            "tone": user.settings.tone,
            "spent_this_week": fmt_dollars(summary.spent_this_week_cents),
            "usual_weekly_spend": fmt_dollars(summary.avg_weekly_spend_cents),
            "purchases_this_week": summary.purchases_this_week,
            "weekly_budget": fmt_dollars(summary.weekly_budget_cents),
            "remaining_this_week": remaining_text(summary),
            "days_left_in_week": summary.days_left_in_week,
            "top_merchants": [{"merchant": m.merchant, "spent": fmt_dollars(m.total_cents)} for m in merchants],
        }
        try:
            # same models as the nudges
            draft, _ = await ask_llm("nudge", CHECKIN_PROMPT, "FACTS:\n" + json.dumps(facts, indent=2), CheckInDraft)
            headline, message = draft.headline, draft.message
        except LLMError as e:
            logger.warning("check-in LLM failed, using the plain message: %s", e)

    return CheckIn(
        generated_at=datetime.now(UTC),
        headline=headline,
        message=message,
        budget=summary,
        top_merchants=merchants,
    )
