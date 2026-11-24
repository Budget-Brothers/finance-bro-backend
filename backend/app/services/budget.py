import calendar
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


def main_budget(summary):
    """The budget nudges compare against: weekly if they set one, otherwise monthly.
    Returns (cents left, days left, "week" or "month"), or None if neither is set."""
    if summary.remaining_this_week_cents is not None:
        return summary.remaining_this_week_cents, summary.days_left_in_week, "week"
    if summary.remaining_this_month_cents is not None:
        return summary.remaining_this_month_cents, summary.days_left_in_month, "month"
    return None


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
    month_start = today.replace(day=1)
    spent_month, _ = spent_between(db, user.id, month_start, today)
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    spent_prev_8_weeks, _ = spent_between(db, user.id, week_start - timedelta(weeks=8), week_start - timedelta(days=1))

    weekly = user.settings.weekly_budget_cents  # 0 = not set
    monthly = user.settings.monthly_budget_cents  # 0 = not set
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
        month_started_on=month_start,
        monthly_budget_cents=monthly,
        spent_this_month_cents=spent_month,
        remaining_this_month_cents=monthly - spent_month if monthly else None,
        days_left_in_month=days_in_month - today.day + 1,  # includes today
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
    budget = main_budget(summary)
    total = fmt_dollars(cart_total_cents)

    if budget is None:
        return f"{noun} is {total}. Set a weekly or monthly budget to see its impact."
    left, days, period = budget
    if left <= 0:
        return f"You're already {fmt_dollars(-left)} over this {period}'s budget."
    if cart_total_cents > left:
        return f"{noun} ({total}) would put you {fmt_dollars(cart_total_cents - left)} over this {period}'s budget."

    pct = round(100 * cart_total_cents / left)
    when = f"today, the last day of your budget {period}" if days == 1 else f"for the next {days} days"
    return f"{noun} ({total}) uses {pct}% of the {fmt_dollars(left)} you have left {when}."


def spending_above_usual(summary):
    usual = summary.avg_weekly_spend_cents
    return usual > 0 and summary.spent_this_week_cents > 1.5 * usual


def get_severity(summary, cart_total_cents):
    budget = main_budget(summary)
    if budget is None:
        return "info"
    left = budget[0]
    if cart_total_cents > left:
        return "warning"
    if cart_total_cents >= 0.25 * left or spending_above_usual(summary):
        return "caution"
    return "info"
