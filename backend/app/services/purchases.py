import re
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Purchase, PurchaseItem


def normalize_merchant(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())  # "Amazon.com" -> "amazoncom"


def same_merchant(a, b):
    a, b = normalize_merchant(a), normalize_merchant(b)
    # substring check so "amazon" from the extension matches "amazoncom" from a receipt
    return bool(a and b) and (a in b or b in a)


def find_duplicate_order(db, user_id, source, merchant, total_cents, purchased_on):
    # the extension sees the confirmation page and gmail gets the receipt, so the same order can show up
    # from both. match on total + store + date within a day (the email sometimes comes the next day)
    other_sources = ["extension", "manual"] if source == "gmail" else ["gmail"]
    query = select(Purchase).where(
        Purchase.user_id == user_id,
        Purchase.source.in_(other_sources),
        Purchase.total_cents == total_cents,
        Purchase.purchased_on >= purchased_on - timedelta(days=1),
        Purchase.purchased_on <= purchased_on + timedelta(days=1),
    )
    for purchase in db.scalars(query):
        if same_merchant(purchase.merchant, merchant):
            return purchase
    return None


def list_purchases(db, user, since, limit):
    query = (
        select(Purchase)
        .options(selectinload(Purchase.items))
        .where(Purchase.user_id == user.id)
        .order_by(Purchase.purchased_on.desc())
        .limit(limit)
    )
    if since:
        query = query.where(Purchase.purchased_on >= since)
    return list(db.scalars(query))


def add_purchase(db, user, data):
    # extension sent the same order number twice
    if data.source_ref:
        existing = db.scalar(select(Purchase).where(
            Purchase.user_id == user.id,
            Purchase.source == data.source,
            Purchase.source_ref == data.source_ref,
        ))
        if existing:
            return existing

    # already imported from gmail
    dupe = find_duplicate_order(db, user.id, data.source, data.merchant, data.total_cents, data.purchased_on)
    if dupe:
        return dupe

    purchase = Purchase(
        user_id=user.id,
        **data.model_dump(exclude={"items"}),
        items=[PurchaseItem(**item.model_dump()) for item in data.items],
    )
    db.add(purchase)
    db.commit()
    return purchase


def delete_purchase(db, user, purchase_id):
    purchase = db.get(Purchase, purchase_id)
    if purchase is None or purchase.user_id != user.id:
        raise HTTPException(404, "Purchase not found")
    db.delete(purchase)
    db.commit()
