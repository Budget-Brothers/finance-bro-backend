import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException

from app.core.config import get_settings
from app.core.security import decrypt_text, encrypt_text
from app.db.base import as_utc
from app.integrations.gmail import oauth
from app.models import GmailConnection, OAuthState

logger = logging.getLogger(__name__)

STATE_EXPIRES_AFTER = timedelta(minutes=10)


def start_connect(db, user):
    s = get_settings()
    if not (s.google_client_id and s.google_client_secret and s.token_encryption_key):
        raise HTTPException(409, "Gmail isn't set up. Add GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and "
                                 "TOKEN_ENCRYPTION_KEY to .env")
    # google passes this back to /callback, it's the only way we know which user just signed in
    state = secrets.token_urlsafe(24)
    db.add(OAuthState(state=state, user_id=user.id))
    db.commit()
    return oauth.get_auth_url(state)


def finish_connect(db, code, state):
    saved = db.get(OAuthState, state)
    if saved is None or datetime.now(UTC) - as_utc(saved.created_at) > STATE_EXPIRES_AFTER:
        raise HTTPException(400, "This sign-in link expired. Try connecting again from the extension.")
    user_id = saved.user_id
    db.delete(saved)

    refresh_token, email = oauth.exchange_code(code, state)

    # reconnecting (maybe with a different google account) just overwrites the old one
    conn = db.get(GmailConnection, user_id) or GmailConnection(user_id=user_id)
    conn.refresh_token_encrypted = encrypt_text(refresh_token)
    conn.google_email = email
    conn.last_error = None
    db.add(conn)
    db.commit()
    return user_id


def get_status(user):
    if user.gmail is None:
        return {"connected": False}
    return {
        "connected": True,
        "google_email": user.gmail.google_email,
        "last_synced_at": as_utc(user.gmail.last_synced_at) if user.gmail.last_synced_at else None,
        "last_error": user.gmail.last_error,
    }


def revoke_access(conn):
    # if this fails we still delete our copy of the token below, so they're never stuck connected
    try:
        oauth.revoke(decrypt_text(conn.refresh_token_encrypted))
    except Exception as e:
        logger.warning("couldn't revoke google access for %s: %s", conn.user_id, e)


def disconnect(db, user):
    if user.gmail:
        revoke_access(user.gmail)
        db.delete(user.gmail)
        db.commit()
