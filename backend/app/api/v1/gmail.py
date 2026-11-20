from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse

from app.api.deps import CurrentUser, SessionDep
from app.jobs.gmail_sync import run_sync
from app.schemas.gmail import GmailConnectOut, GmailStatus
from app.services import gmail as gmail_service

router = APIRouter(prefix="/gmail", tags=["gmail"])


# returns the google sign-in link, the extension opens it in a new tab
@router.get("/connect", response_model=GmailConnectOut)
def connect(user: CurrentUser, db: SessionDep):
    return {"auth_url": gmail_service.start_connect(db, user)}


# google redirects here after they sign in
@router.get("/callback", response_class=HTMLResponse, include_in_schema=False)
def callback(background_tasks: BackgroundTasks, db: SessionDep, state: str, code: str | None = None,
             error: str | None = None):
    if error or not code:
        return "<h2>Gmail wasn't connected.</h2><p>You can close this tab and try again from the extension.</p>"
    user_id = gmail_service.finish_connect(db, code, state)
    # https://fastapi.tiangolo.com/tutorial/background-tasks/
    # import the last 60 days right away. this runs after the page is sent, and the extension
    # can poll /status (last_synced_at stays empty until it's done)
    background_tasks.add_task(run_sync, [user_id], first_sync=True)
    return "<h2>Gmail connected to Finance Bro.</h2><p>You can close this tab.</p>"


@router.get("/status", response_model=GmailStatus)
def status(user: CurrentUser):
    return gmail_service.get_status(user)


@router.delete("", status_code=204)
def disconnect(user: CurrentUser, db: SessionDep):
    gmail_service.disconnect(db, user)


# takes a while, so it runs in the background. check /status for when it's done
@router.post("/sync", status_code=202)
def sync_now(user: CurrentUser, background_tasks: BackgroundTasks):
    if user.gmail is None:
        raise HTTPException(409, "Gmail is not connected")
    background_tasks.add_task(run_sync, [user.id])
    return {"started": True}
