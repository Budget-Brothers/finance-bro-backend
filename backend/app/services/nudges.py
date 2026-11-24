import asyncio
import json
import logging
from collections import Counter
from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select

from app.core.config import get_settings
from app.db.base import as_utc
from app.integrations.llm.client import ask_llm
from app.integrations.llm.prompts import NUDGE_PROMPT, NudgeDraft
from app.models import Nudge
from app.schemas.nudge import (
    SAVED_MONEY_OUTCOMES,
    CartItem,
    NudgeOutcomeSummary,
    NudgeRequest,
    NudgeResponse,
    PastNudge,
)
from app.services.budget import (
    budget_impact_line,
    fmt_dollars,
    get_budget_summary,
    get_severity,
    get_spending_by_day,
    main_budget,
    remaining_text,
    spending_above_usual,
)
from app.services.history import find_similar, recent_purchases

logger = logging.getLogger(__name__)


def build_facts(req, summary, severity, impact, similar, tone):
    # everything the LLM is allowed to mention. we do all the math here since LLMs are bad at it
    return {
        "stage": req.stage,
        "site": req.site,
        "tone": tone,
        "severity": severity,
        "budget_impact": impact,
        "cart_total": fmt_dollars(req.cart_total_cents),
        "cart_items": [{"name": item.name, "price": fmt_dollars(item.price_cents)} for item in req.cart_items],
        "has_budget": main_budget(summary) is not None,
        "has_weekly_budget": summary.remaining_this_week_cents is not None,
        "weekly_budget": fmt_dollars(summary.weekly_budget_cents),
        "spent_this_week": fmt_dollars(summary.spent_this_week_cents),
        "remaining_this_week": remaining_text(summary),
        "days_left_in_week": summary.days_left_in_week,
        "monthly_budget": fmt_dollars(summary.monthly_budget_cents),
        "spent_this_month": fmt_dollars(summary.spent_this_month_cents),
        "remaining_this_month": ("no budget set" if summary.remaining_this_month_cents is None
                                 else fmt_dollars(summary.remaining_this_month_cents)),
        "days_left_in_month": summary.days_left_in_month,
        "usual_weekly_spend": fmt_dollars(summary.avg_weekly_spend_cents),
        "spending_above_usual_this_week": spending_above_usual(summary),
        # the LLM sends back the indexes of the ones that are real repeats
        "similar_purchase_candidates": [
            {"index": i, "cart_item": s.cart_item, "previous_item": s.previous_item, "purchased_on": str(s.purchased_on)}
            for i, s in enumerate(similar)
        ],
    }


def template_nudge(facts):
    """Used in mock mode, or when the LLM call fails."""
    similar = facts["similar_purchase_candidates"]

    if similar:
        prev = similar[0]
        headline = "Don't you already have one?"
        message = f'You got "{prev["previous_item"]}" on {prev["purchased_on"]}. Still want another?'
    elif facts["severity"] == "warning":
        headline = "This puts you over budget"
        message = "Up to you, but maybe give it a day?"
    elif facts["spending_above_usual_this_week"]:
        headline = "Big spending week"
        message = f"{facts['spent_this_week']} so far this week. Usually it's more like {facts['usual_weekly_spend']}."
    elif facts["severity"] == "caution":
        headline = "Worth a second look"
        period = "week" if facts["has_weekly_budget"] else "month"
        message = f"This is a pretty big chunk of what's left for the {period}."
    elif not facts["has_budget"]:
        headline = "No budget set yet"
        message = "Set a budget in Finance Bro and I'll keep an eye on carts like this."
    else:
        headline = "You're good"
        message = "This fits in your budget."

    # on product pages, stay quiet unless there's actually something to say
    show = facts["severity"] != "info" or facts["stage"] == "checkout" or bool(similar)
    return NudgeDraft(
        show=show,
        headline=headline,
        message=message,
        confirmed_similar=[0] if similar else [],
        suggested_actions=["save_for_later", "continue"] if show else ["continue"],
    )


async def generate_nudge(facts):
    """Returns (draft, who wrote it)."""
    settings = get_settings()
    if settings.llm_provider == "mock":
        return template_nudge(facts), "mock"

    try:
        # short timeout since they're sitting on the checkout page
        return await asyncio.wait_for(
            ask_llm("nudge", NUDGE_PROMPT, "FACTS:\n" + json.dumps(facts, indent=2), NudgeDraft),
            timeout=settings.nudge_timeout_seconds,
        )
    except Exception as e:
        logger.warning("LLM nudge failed, using the template: %s", e)
        return template_nudge(facts), "template"


async def create_nudge(db, user, req):
    if not user.settings.nudges_enabled:
        raise HTTPException(409, "Nudges are turned off in settings")

    summary = get_budget_summary(db, user)
    severity = get_severity(summary, req.cart_total_cents)
    noun = "This item" if req.stage == "browsing" else "This cart"
    impact = budget_impact_line(summary, req.cart_total_cents, noun)
    similar = find_similar([item.name for item in req.cart_items], recent_purchases(db, user.id))

    facts = build_facts(req, summary, severity, impact, similar, user.settings.tone)
    draft, model = await generate_nudge(facts)

    # don't let the LLM hide an over-budget warning
    if severity == "warning":
        draft.show = True
    # only keep matches the LLM agreed with. the bounds check matters, a negative index would still "work"
    confirmed = [similar[i] for i in draft.confirmed_similar if 0 <= i < len(similar)]

    nudge = Nudge(
        user_id=user.id,
        stage=req.stage,
        site=req.site,
        page_url=req.page_url,
        cart_total_cents=req.cart_total_cents,
        context=facts,
        headline=draft.headline,
        message=draft.message,
        severity=severity,
        model=model,
    )
    db.add(nudge)
    db.commit()

    return NudgeResponse(
        nudge_id=nudge.id,
        show=draft.show,
        severity=severity,
        headline=draft.headline,
        message=draft.message,
        budget_impact=impact,
        similar_purchases=confirmed,
        suggested_actions=draft.suggested_actions,
        budget=summary,
        spending_by_day=get_spending_by_day(db, user.id, last_day=summary.as_of),
    )


async def create_product_nudge(db, user, product):
    # a product page is basically a one item cart
    req = NudgeRequest(
        stage="browsing",
        site=product.site,
        page_url=product.page_url,
        cart_items=[CartItem(name=product.product_name, price_cents=product.price_cents)],
        cart_total_cents=product.price_cents,
    )
    return await create_nudge(db, user, req)


def to_past_nudge(nudge):
    return PastNudge(
        nudge_id=nudge.id,
        created_at=as_utc(nudge.created_at),
        stage=nudge.stage,
        site=nudge.site,
        page_url=nudge.page_url,
        cart_total_cents=nudge.cart_total_cents,
        cart_item_names=[item["name"] for item in nudge.context.get("cart_items", [])],
        severity=nudge.severity,
        headline=nudge.headline,
        message=nudge.message,
        outcome=nudge.outcome,
        outcome_at=as_utc(nudge.outcome_at) if nudge.outcome_at else None,
    )


def set_outcome(db, user, nudge_id, outcome):
    nudge = db.get(Nudge, nudge_id)
    if nudge is None or nudge.user_id != user.id:
        raise HTTPException(404, "Nudge not found")
    nudge.outcome = outcome  # last one wins, e.g. "proceeded" then "purchased"
    nudge.outcome_at = datetime.now(UTC)
    db.commit()
    return to_past_nudge(nudge)


def local_midnight_utc(user, day):
    # created_at is stored in UTC, but "since monday" should mean monday where the user is
    return datetime.combine(day, time.min, tzinfo=ZoneInfo(user.settings.timezone)).astimezone(UTC)


def list_nudges(db, user, outcome=None, since=None, limit=50):
    query = select(Nudge).where(Nudge.user_id == user.id).order_by(Nudge.created_at.desc()).limit(limit)
    if outcome == "none":
        query = query.where(Nudge.outcome.is_(None))
    elif outcome:
        query = query.where(Nudge.outcome == outcome)
    if since:
        query = query.where(Nudge.created_at >= local_midnight_utc(user, since))
    return [to_past_nudge(n) for n in db.scalars(query)]


def outcome_summary(db, user, since=None):
    query = select(Nudge).where(Nudge.user_id == user.id)
    if since:
        query = query.where(Nudge.created_at >= local_midnight_utc(user, since))

    nudges = list(db.scalars(query))
    answered = [n for n in nudges if n.outcome]
    return NudgeOutcomeSummary(
        since=since,
        total_nudges=len(nudges),
        nudges_without_outcome=len(nudges) - len(answered),
        count_by_outcome=dict(Counter(n.outcome for n in answered)),
        money_saved_cents=sum(n.cart_total_cents for n in answered if n.outcome in SAVED_MONEY_OUTCOMES),
    )
