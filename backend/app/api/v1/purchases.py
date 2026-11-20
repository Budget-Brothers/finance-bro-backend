from datetime import date

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, SessionDep
from app.schemas.budget import BudgetSummary, DaySpending
from app.schemas.purchase import PurchaseCreate, PurchaseOut
from app.services import purchases as purchase_service
from app.services.budget import get_budget_summary, get_spending_by_day, user_today

router = APIRouter(tags=["purchases"])


@router.get("/purchases", response_model=list[PurchaseOut])
def list_purchases(user: CurrentUser, db: SessionDep, since: date | None = None,
                   limit: int = Query(default=100, ge=1, le=500)):
    return purchase_service.list_purchases(db, user, since, limit)


# the extension sends this from the order confirmation page
@router.post("/purchases", response_model=PurchaseOut, status_code=201)
def add_purchase(body: PurchaseCreate, user: CurrentUser, db: SessionDep):
    return purchase_service.add_purchase(db, user, body)


@router.delete("/purchases/{purchase_id}", status_code=204)
def delete_purchase(purchase_id: str, user: CurrentUser, db: SessionDep):
    purchase_service.delete_purchase(db, user, purchase_id)


@router.get("/budget/summary", response_model=BudgetSummary)
def budget_summary(user: CurrentUser, db: SessionDep):
    return get_budget_summary(db, user)


# per-day spending split by category, for the charts
@router.get("/spending/daily", response_model=list[DaySpending])
def daily_spending(user: CurrentUser, db: SessionDep, days: int = Query(default=7, ge=1, le=90)):
    return get_spending_by_day(db, user.id, last_day=user_today(user), days=days)
