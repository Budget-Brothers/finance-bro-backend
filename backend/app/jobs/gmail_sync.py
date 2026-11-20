"""Pulls Amazon receipts out of Gmail and saves them as purchases.

Runs every day from the scheduler, right after someone connects Gmail, or by hand:
    .venv/bin/python -m app.jobs.gmail_sync
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from google.auth.exceptions import RefreshError
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import decrypt_text
from app.db.session import SessionLocal, create_tables
from app.integrations.gmail import client as gmail_client
from app.integrations.gmail.receipt_parser import looks_like_receipt, parse_date, read_receipt
from app.models import GmailConnection, GmailProcessedMessage, Purchase, PurchaseItem
from app.schemas.gmail import SyncResult
from app.services.purchases import find_duplicate_order

logger = logging.getLogger(__name__)

LOOKBACK = timedelta(days=60)  # cheap, since emails we've already seen get skipped


def save_receipt(db, user_id, email, receipt, purchased_on):
    db.add(Purchase(
        user_id=user_id,
        source="gmail",
        source_ref=email.id,
        merchant="Amazon",  # the search query only finds amazon emails
        total_cents=receipt.total_cents,
        currency=receipt.currency or "USD",
        purchased_on=purchased_on,
        category=receipt.category,
        items=[PurchaseItem(name=i.name, quantity=i.quantity, unit_price_cents=i.unit_price_cents)
               for i in receipt.items],
    ))


async def sync_user(db, conn, first_sync=False):
    """Returns (emails found, purchases added). first_sync skips the per-sync email limit."""
    settings = get_settings()

    # receipts only go to groq (see llm/client.py). nothing gets marked as seen here,
    # so everything still gets imported once a key is added
    if settings.llm_provider != "groq" or not settings.groq_api_key:
        conn.last_synced_at = datetime.now(UTC)
        conn.last_error = "Receipts can't be imported without a Groq key (LLM_PROVIDER=groq)"
        db.commit()
        return 0, 0

    gmail = gmail_client.connect(decrypt_text(conn.refresh_token_encrypted))
    # the google client isn't async, so run it in a thread or it blocks the whole server
    email_ids = await asyncio.to_thread(gmail_client.find_order_email_ids, gmail, datetime.now(UTC) - LOOKBACK)
    seen = set(db.scalars(select(GmailProcessedMessage.message_id).where(GmailProcessedMessage.user_id == conn.user_id)))

    llm_calls = 0
    added = 0
    for email_id in email_ids:
        if email_id in seen:
            continue
        if not first_sync and llm_calls >= settings.gmail_max_emails_per_sync:
            break  # the rest get picked up next time

        email = await asyncio.to_thread(gmail_client.get_email, gmail, email_id)
        is_purchase = False
        if looks_like_receipt(email):
            llm_calls += 1
            receipt = await read_receipt(email)
            if receipt.is_purchase_confirmation and receipt.total_cents is not None:
                is_purchase = True
                purchased_on = parse_date(receipt.purchased_on, email.received_at.date())
                # skip it if the extension already logged this order from the confirmation page
                if not find_duplicate_order(db, conn.user_id, "gmail", "Amazon", receipt.total_cents, purchased_on):
                    save_receipt(db, conn.user_id, email, receipt, purchased_on)
                    added += 1
            await asyncio.sleep(settings.gmail_seconds_between_emails)  # groq free tier rate limit

        db.add(GmailProcessedMessage(user_id=conn.user_id, message_id=email_id, was_purchase=is_purchase))
        db.commit()

    conn.last_synced_at = datetime.now(UTC)
    conn.last_error = None
    db.commit()
    return len(email_ids), added


async def sync_all(db, user_ids=None, first_sync=False):
    query = select(GmailConnection)
    if user_ids is not None:
        query = query.where(GmailConnection.user_id.in_(user_ids))

    result = SyncResult()
    for conn in db.scalars(query).all():
        result.users_synced += 1
        try:
            found, added = await sync_user(db, conn, first_sync)
            result.emails_found += found
            result.purchases_added += added
        except Exception as e:
            logger.exception("gmail sync failed for %s", conn.user_id)
            db.rollback()
            # RefreshError = they removed our access, or the 7 day token from google's "testing" mode ran out
            conn.last_error = "reconnect_required" if isinstance(e, RefreshError) else str(e)
            db.commit()
            result.users_with_errors += 1

    logger.info("gmail sync done: %s", result.model_dump())
    return result


async def run_sync(user_ids=None, first_sync=False):
    # background tasks run after the request's db session is already closed, so open a new one
    with SessionLocal() as db:
        return await sync_all(db, user_ids, first_sync)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    create_tables()
    print(asyncio.run(run_sync()).model_dump_json(indent=2))
