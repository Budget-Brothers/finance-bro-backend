import re
from datetime import date

from app.integrations.llm.client import ask_llm
from app.integrations.llm.prompts import RECEIPT_PROMPT, ReceiptExtraction

PRICE_RE = re.compile(r"(\$|USD|US\$)\s?\d|\d+\.\d{2}\s?(USD)?\b")  # "$12", "USD 12", "12.99"
ORDER_WORDS_RE = re.compile(r"total|subtotal|tax|order|qty|quantity|item|paid|charged|receipt", re.IGNORECASE)
MAX_CHARS = 6000  # roughly 1500 tokens


def looks_like_receipt(email):
    # no price anywhere means it's not a receipt, so don't waste an LLM call on it
    return PRICE_RE.search(email.body_text) is not None


def shorten(text):
    # the bottom of amazon emails is mostly recommendations, but the order total is usually down there too.
    # so keep the first half as is, and after that only lines with a price or an order-ish word
    if len(text) <= MAX_CHARS:
        return text
    half = MAX_CHARS // 2
    rest = [line for line in text[half:].splitlines() if PRICE_RE.search(line) or ORDER_WORDS_RE.search(line)]
    return (text[:half] + "\n...\n" + "\n".join(rest))[:MAX_CHARS]


async def read_receipt(email):
    prompt = (
        f"Email date: {email.received_at.date()}\n"
        f"From: {email.sender}\n"
        f"Subject: {email.subject}\n\n"
        f"<email_body>\n{shorten(email.body_text)}\n</email_body>"
    )
    receipt, _ = await ask_llm("receipt", RECEIPT_PROMPT, prompt, ReceiptExtraction, retry_on_rate_limit=True)
    return receipt


def parse_date(text, fallback):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return fallback
