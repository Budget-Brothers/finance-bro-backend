from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.schemas.user import SettingsOut, SettingsUpdate, UserCreated
from app.services import users as user_service

router = APIRouter(tags=["users"])


# the extension calls this once when it's installed and keeps the token
@router.post("/users", response_model=UserCreated, status_code=201)
def create_user(db: SessionDep):
    return user_service.create_user(db)


# deletes the user and all their data
@router.delete("/users/me", status_code=204)
def delete_me(user: CurrentUser, db: SessionDep):
    user_service.delete_user(db, user)


@router.get("/settings", response_model=SettingsOut)
def read_settings(user: CurrentUser):
    return user_service.settings_response(user)


@router.put("/settings", response_model=SettingsOut)
def update_settings(body: SettingsUpdate, user: CurrentUser, db: SessionDep):
    return user_service.update_settings(db, user, body)
