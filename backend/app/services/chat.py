import asyncio
import json
import logging

from fastapi import HTTPException

from app.core.config import get_settings
from app.integrations.llm.client import ask_llm_text
from app.integrations.llm.prompts import CHAT_PROMPT
from app.models import Nudge
from app.schemas.chat import ChatResponse

logger = logging.getLogger(__name__)


async def chat(db, user, nudge_id, messages):
    """Reply to the user about one of their nudges. Nothing gets saved, the extension keeps the messages."""
    nudge = db.get(Nudge, nudge_id)
    if nudge is None or nudge.user_id != user.id:
        raise HTTPException(404, "Nudge not found")

    if get_settings().llm_provider == "mock":
        return ChatResponse(reply="(mock reply, no LLM set up) " + nudge.message, model="mock")

    # the LLM gets the same facts it wrote the nudge from, then the nudge, then what they said after
    convo = [
        {"role": "system", "content": CHAT_PROMPT + "\nFACTS:\n" + json.dumps(nudge.context, indent=2)},
        {"role": "assistant", "content": f"{nudge.headline}\n{nudge.message}"},
    ]
    convo += [m.model_dump() for m in messages]

    try:
        reply, model = await asyncio.wait_for(ask_llm_text("nudge", convo, max_tokens=1500), timeout=25)
    except Exception as e:
        logger.warning("nudge chat failed: %s", e)
        raise HTTPException(503, "Chat isn't available right now, try again in a bit") from e

    return ChatResponse(reply=reply, model=model)
