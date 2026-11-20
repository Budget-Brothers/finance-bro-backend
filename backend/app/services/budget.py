from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.models import Purchase
from app.schemas.budget import BudgetSummary, DaySpending


def fmt_dollars(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:,.2f}"


def remaining_text(summary):
    if summary.remaining_this_week_cents is None:
        return "no budget set"
    return fmt_dollars(summary.remaining_this_week_cents)


def user_today(user):
    # their today, not the server's
    return datetime.now(ZoneInfo(user.settings.timezone)).date()


def spent_between(db, user_id, start, end):
    """(total cents, number of purchases), both days included."""
    total, count = db.execute(
        select(func.sum(Purchase.total_cents), func.count(Purchase.id))
        .where(Purchase.user_id == user_id, Purchase.purchased_on >= start, Purchase.purchased_on <= end)
    ).one()
    return total or 0, count  # sum() gives None when there are no rows


def get_budget_summary(db, user, today=None):
    today = today or user_today(user)
    week_start = today - timedelta(days=today.weekday())  # monday

    spent_today, _ = spent_between(db, user.id, today, today)
    spent_week, purchases_week = spent_between(db, user.id, week_start, today)
    # "usual week" = average of the 8 weeks before this one. this still divides by 8 for brand new
    # users so it starts out low, but that's fine for now
    spent_prev_8_weeks, _ = spent_between(db, user.id, week_start - timedelta(weeks=8), week_start - timedelta(days=1))

    weekly = user.settings.weekly_budget_cents  # 0 = not set
    daily = user.settings.daily_budget_cents
    return BudgetSummary(
        as_of=today,
        week_started_on=week_start,
        weekly_budget_cents=weekly,
        spent_today_cents=spent_today,
        spent_this_week_cents=spent_week,
        remaining_this_week_cents=weekly - spent_week if weekly else None,
        days_left_in_week=7 - today.weekday(),  # includes today
        purchases_this_week=purchases_week,
        daily_budget_cents=daily,
        remaining_today_cents=daily - spent_today if daily else None,
        avg_weekly_spend_cents=spent_prev_8_weeks // 8,
    )


def get_spending_by_day(db, user_id, last_day, days=7):
    """Oldest first. Days with nothing spent are still in there so the chart doesn't have gaps."""
    first_day = last_day - timedelta(days=days - 1)
    rows = db.execute(
        select(Purchase.purchased_on, Purchase.category, func.sum(Purchase.total_cents))
        .where(Purchase.user_id == user_id, Purchase.purchased_on >= first_day, Purchase.purchased_on <= last_day)
        .group_by(Purchase.purchased_on, Purchase.category)
    )

    by_day = {}
    for i in range(days):
        day = first_day + timedelta(days=i)
        by_day[day] = DaySpending(day=day, total_cents=0, by_category={})

    for day, category, cents in rows:
        entry = by_day[day]
        category = category or "other"
        entry.by_category[category] = entry.by_category.get(category, 0) + cents
        entry.total_cents += cents

    return list(by_day.values())


def budget_impact_line(summary, cart_total_cents, noun="This cart"):
    """One sentence comparing the cart to the budget. No LLM involved, so this works even when it's down."""
    left = summary.remaining_this_week_cents
    total = fmt_dollars(cart_total_cents)

    if left is None:
        return f"{noun} is {total}. Set a weekly budget to see its impact."
    if left <= 0:
        return f"You're already {fmt_dollars(-left)} over this week's budget."
    if cart_total_cents > left:
        return f"{noun} ({total}) would put you {fmt_dollars(cart_total_cents - left)} over this week's budget."

    pct = round(100 * cart_total_cents / left)
    days = summary.days_left_in_week
    when = "today, the last day of your budget week" if days == 1 else f"for the next {days} days"
    return f"{noun} ({total}) uses {pct}% of the {fmt_dollars(left)} you have left {when}."


def spending_above_usual(summary):
    usual = summary.avg_weekly_spend_cents
    return usual > 0 and summary.spent_this_week_cents > 1.5 * usual


def get_severity(summary, cart_total_cents):
    left = summary.remaining_this_week_cents
    if left is None:
        return "info"
    if cart_total_cents > left:
        return "warning"
    if cart_total_cents >= 0.25 * left or spending_above_usual(summary):
        return "caution"
    return "info"
