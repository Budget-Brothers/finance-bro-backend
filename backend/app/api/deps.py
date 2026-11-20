from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_api_token
from app.db.session import get_db
from app.models import User

SessionDep = Annotated[Session, Depends(get_db)]

bearer = HTTPBearer(auto_error=False)  # so we can send our own 401 messages


def get_current_user(db: SessionDep, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if creds is None:
        raise HTTPException(401, "Missing token")
    user = db.scalar(select(User).where(User.api_token_hash == hash_api_token(creds.credentials)))
    if user is None:
        raise HTTPException(401, "Invalid token")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
