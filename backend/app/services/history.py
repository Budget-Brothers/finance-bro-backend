"""Fuzzy matching cart items against things the user already bought."""

import re
from datetime import date, timedelta
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Purchase
from app.schemas.nudge import SimilarPurchase

STOPWORDS = {"the", "a", "an", "and", "with", "for", "of", "in", "pack", "set", "new", "size", "color"}
MATCH_THRESHOLD = 0.45


def recent_purchases(db, user_id, days=90):
    query = (
        select(Purchase)
        .options(selectinload(Purchase.items))
        .where(Purchase.user_id == user_id, Purchase.purchased_on >= date.today() - timedelta(days=days))
        .order_by(Purchase.purchased_on.desc())
        .limit(50)
    )
    return list(db.scalars(query))


def keywords(name):
    return {w for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in STOPWORDS and len(w) > 2}


def similarity(a, b):
    """0 to 1. Best of word overlap and character similarity."""
    words_a, words_b = keywords(a), keywords(b)
    word_score = len(words_a & words_b) / len(words_a | words_b) if words_a and words_b else 0
    # word overlap misses model numbers like XM4 vs XM5, the character ratio catches those.
    # it's easier to fool though, so it gets weighted down
    char_score = SequenceMatcher(None, a.lower(), b.lower()).ratio() * 0.8
    return max(word_score, char_score)


def find_similar(cart_item_names, purchases):
    # these are just candidates, the LLM decides if they're really the same kind of thing
    matches = []
    for name in cart_item_names:
        best, best_score = None, MATCH_THRESHOLD
        for purchase in purchases:
            for item in purchase.items:
                score = similarity(name, item.name)
                if score >= best_score:
                    best_score = score
                    best = SimilarPurchase(cart_item=name, previous_item=item.name,
                                           purchased_on=purchase.purchased_on)
        if best:
            matches.append(best)
    return matches
