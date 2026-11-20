from datetime import datetime

from pydantic import BaseModel


class GmailConnectOut(BaseModel):
    auth_url: str


class GmailStatus(BaseModel):
    connected: bool
    google_email: str | None = None
    last_synced_at: datetime | None = None
    last_error: str | None = None  # "reconnect_required" means they need to sign in again


class SyncResult(BaseModel):
    users_synced: int = 0
    emails_found: int = 0
    purchases_added: int = 0
    users_with_errors: int = 0
