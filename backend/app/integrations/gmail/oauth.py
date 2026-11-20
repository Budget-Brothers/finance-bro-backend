"""Google sign-in for Gmail. It happens on the backend instead of the extension because we need a
refresh token for the daily sync.

https://developers.google.com/identity/protocols/oauth2/web-server
"""

import httpx
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from app.core.config import get_settings


# https://google-auth-oauthlib.readthedocs.io/en/latest/reference/google_auth_oauthlib.flow.html
def make_flow(state=None):
    s = get_settings()
    client_config = {
        "web": {
            "client_id": s.google_client_id,
            "client_secret": s.google_client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }
    return Flow.from_client_config(
        client_config,
        scopes=s.gmail_scopes,
        state=state,
        redirect_uri=s.google_redirect_url,
        # the code verifier only works if the same Flow object starts and finishes the sign-in.
        # /connect and /callback are separate requests so it'd get lost, so it's off
        autogenerate_code_verifier=False,
    )


def get_auth_url(state):
    # without offline + consent google doesn't hand out a refresh token
    url, _ = make_flow(state).authorization_url(access_type="offline", prompt="consent")
    return url


def exchange_code(code, state):
    """Returns (refresh_token, gmail address)."""
    flow = make_flow(state)
    flow.fetch_token(code=code)
    creds = flow.credentials
    # https://developers.google.com/workspace/gmail/api/reference/rest/v1/users/getProfile
    gmail = build("gmail", "v1", credentials=creds, cache_discovery=False)
    profile = gmail.users().getProfile(userId="me").execute()
    return creds.refresh_token, profile.get("emailAddress")


# https://developers.google.com/identity/protocols/oauth2/web-server#tokenrevoke
def revoke(refresh_token):
    httpx.post("https://oauth2.googleapis.com/revoke", data={"token": refresh_token}, timeout=10)
