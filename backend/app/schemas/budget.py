from datetime import date

from pydantic import BaseModel


class BudgetSummary(BaseModel):
    as_of: date  # today, in the user's timezone
    week_started_on: date  # budget weeks run Monday to Sunday
    weekly_budget_cents: int  # 0 if they haven't set one
    spent_today_cents: int
    spent_this_week_cents: int
    remaining_this_week_cents: int | None  # None if they haven't set a weekly budget
    days_left_in_week: int  # counting today
    purchases_this_week: int
    month_started_on: date
    monthly_budget_cents: int  # 0 if they haven't set one
    spent_this_month_cents: int
    remaining_this_month_cents: int | None  # None if they haven't set a monthly budget
    days_left_in_month: int  # counting today
    daily_budget_cents: int | None
    remaining_today_cents: int | None  # None if they haven't set a daily budget
    avg_weekly_spend_cents: int  # average over the 8 weeks before this one


class DaySpending(BaseModel):
    day: date
    total_cents: int
    by_category: dict[str, int]  # {"electronics": 19999, "food": 1250}
