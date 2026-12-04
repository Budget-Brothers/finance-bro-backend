from datetime import date
from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, SessionDep
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.nudge import (
    CheckIn,
    NudgeOutcomeIn,
    NudgeOutcomeSummary,
    NudgeRequest,
    NudgeResponse,
    Outcome,
    PastNudge,
    ProductPageRequest,
)
from app.services import chat as chat_service
from app.services import nudges as nudge_service
from app.services.checkins import create_checkin

router = APIRouter(tags=["nudges"])


# cart and checkout pages. if "show" is false the extension shouldn't display anything
@router.post("/nudges", response_model=NudgeResponse)
async def cart_nudge(body: NudgeRequest, user: CurrentUser, db: SessionDep):
    return await nudge_service.create_nudge(db, user, body)


# the pop-up when they click "Buy now" or "Add to cart" on a product page. same response as /nudges
@router.post("/nudges/product", response_model=NudgeResponse)
async def product_nudge(body: ProductPageRequest, user: CurrentUser, db: SessionDep):
    return await nudge_service.create_product_nudge(db, user, body)


# what they did after seeing it, e.g. {"outcome": "declined"}. sending another one replaces it
@router.post("/nudges/{nudge_id}/outcome", response_model=PastNudge)
def set_outcome(nudge_id: str, body: NudgeOutcomeIn, user: CurrentUser, db: SessionDep):
    return nudge_service.set_outcome(db, user, nudge_id, body.outcome)


# follow-up chat about a nudge. send every message after the nudge (oldest first, last one from the user).
# the nudge itself and the facts behind it come from the database
@router.post("/nudges/{nudge_id}/chat", response_model=ChatResponse)
async def nudge_chat(nudge_id: str, body: ChatRequest, user: CurrentUser, db: SessionDep):
    return await chat_service.chat(db, user, nudge_id, body.messages)


# newest first. ?outcome=none gets the unanswered ones, ?since=2026-11-01 filters by date
@router.get("/nudges", response_model=list[PastNudge])
def list_nudges(user: CurrentUser, db: SessionDep, outcome: Outcome | Literal["none"] | None = None,
                since: date | None = None, limit: int = Query(default=50, ge=1, le=500)):
    return nudge_service.list_nudges(db, user, outcome, since, limit)


# counts per outcome and money saved
@router.get("/nudges/summary", response_model=NudgeOutcomeSummary)
def nudge_summary(user: CurrentUser, db: SessionDep, since: date | None = None):
    return nudge_service.outcome_summary(db, user, since)


@router.get("/checkins/weekly", response_model=CheckIn)
async def weekly_checkin(user: CurrentUser, db: SessionDep):
    return await create_checkin(db, user)
