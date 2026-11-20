import base64
from dataclasses import dataclass
from datetime import UTC, datetime

from bs4 import BeautifulSoup  # https://www.crummy.com/software/BeautifulSoup/bs4/doc/
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from app.core.config import get_settings


@dataclass
class Email:
    id: str
    subject: str
    sender: str
    received_at: datetime
    body_text: str


# https://github.com/googleapis/google-api-python-client
# https://googleapis.dev/python/google-auth/latest/reference/google.oauth2.credentials.html
def connect(refresh_token):
    s = get_settings()
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=s.google_client_id,
        client_secret=s.google_client_secret,
        scopes=s.gmail_scopes,
    )
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


# https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list
# the query works just like the gmail search bar: https://support.google.com/mail/answer/7190
def find_order_email_ids(gmail, since, limit=200):
    query = f"{get_settings().gmail_search_query} after:{int(since.timestamp())}"
    ids = []
    request = gmail.users().messages().list(userId="me", q=query, maxResults=100)
    while request is not None and len(ids) < limit:
        page = request.execute()
        ids += [m["id"] for m in page.get("messages", [])]
        request = gmail.users().messages().list_next(request, page)
    return ids[:limit]


def decode(data):
    # gmail leaves off the "=" padding and python's base64 errors without it
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace")


def collect_parts(part, plain, html):
    # parts can have parts inside them (multipart/alternative, attachments etc) so go through all of them
    data = part.get("body", {}).get("data")
    if data and part.get("mimeType") == "text/plain":
        plain.append(decode(data))
    elif data and part.get("mimeType") == "text/html":
        html.append(decode(data))
    for child in part.get("parts", []):
        collect_parts(child, plain, html)


def get_body_text(payload):
    plain, html = [], []
    collect_parts(payload, plain, html)
    if plain:
        text = "\n".join(plain)
    else:
        text = BeautifulSoup("\n".join(html), "html.parser").get_text("\n")
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


# https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get
def get_email(gmail, email_id):
    msg = gmail.users().messages().get(userId="me", id=email_id, format="full").execute()
    headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
    return Email(
        id=email_id,
        subject=headers.get("subject", ""),
        sender=headers.get("from", ""),
        received_at=datetime.fromtimestamp(int(msg["internalDate"]) / 1000, tz=UTC),  # internalDate is in ms
        body_text=get_body_text(msg["payload"]),
    )
