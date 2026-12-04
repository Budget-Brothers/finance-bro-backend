"""Sends a prompt to Groq or Gemini and parses the JSON that comes back into a pydantic model.

Both have OpenAI-compatible endpoints, so the openai package works for both.
"""

# https://github.com/openai/openai-python

import asyncio
import json
import logging

import openai

from app.core.config import get_settings

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1"  # https://console.groq.com/docs/openai
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"  # https://ai.google.dev/gemini-api/docs/openai


class LLMError(Exception):
    pass


def get_providers(task):
    """(name, client, model) to try in order. task is "nudge" or "receipt"."""
    s = get_settings()
    providers = []

    if s.llm_provider == "groq" and s.groq_api_key:
        client = openai.AsyncOpenAI(base_url=GROQ_URL, api_key=s.groq_api_key, max_retries=0, timeout=30)
        model = s.groq_nudge_model if task == "nudge" else s.groq_receipt_model
        providers.append(("groq", client, model))

    # never send emails to gemini, the free tier lets google use whatever you send it
    if task == "nudge" and s.gemini_api_key and "gemini" in (s.llm_provider, s.llm_fallback_provider):
        client = openai.AsyncOpenAI(base_url=GEMINI_URL, api_key=s.gemini_api_key, max_retries=0, timeout=30)
        providers.append(("gemini", client, s.gemini_model))

    if not providers:
        raise LLMError(f"No LLM set up for {task}")
    return providers


def inline_refs(node, defs):
    # pydantic puts nested models (like ExtractedItem) under "$defs" and points to them with "$ref",
    # but groq wanted everything written out in place. also drops the "title" keys pydantic adds everywhere
    if isinstance(node, list):
        return [inline_refs(x, defs) for x in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        return inline_refs(defs[node["$ref"].split("/")[-1]], defs)
    return {k: inline_refs(v, defs) for k, v in node.items() if k != "title"}


def get_schema(model_cls):
    schema = model_cls.model_json_schema()
    defs = schema.pop("$defs", {})
    return inline_refs(schema, defs)


async def call_llm(name, client, model, system, user_msg, model_cls):
    schema = get_schema(model_cls)
    if name == "groq":
        # https://console.groq.com/docs/structured-outputs
        response_format = {
            "type": "json_schema",
            "json_schema": {"name": model_cls.__name__, "strict": True, "schema": schema},
        }
    else:
        # for gemini we just ask for json and paste the schema into the prompt
        response_format = {"type": "json_object"}
        system += "\n\nReply with only a JSON object matching this schema:\n" + json.dumps(schema)

    resp = await client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user_msg}],
        response_format=response_format,
        reasoning_effort="low",  # https://console.groq.com/docs/reasoning
    )
    return model_cls.model_validate_json(resp.choices[0].message.content)


async def ask_llm(task, system, user_msg, model_cls, retry_on_rate_limit=False):
    """Tries each provider until one works. Returns (answer, "provider:model").

    Only the gmail sync retries on rate limits. Nudges can't wait around.
    """
    errors = []
    for name, client, model in get_providers(task):
        attempts = 4 if retry_on_rate_limit else 1
        for attempt in range(attempts):
            try:
                answer = await call_llm(name, client, model, system, user_msg, model_cls)
                return answer, f"{name}:{model}"
            except openai.RateLimitError:
                errors.append(f"{name} rate limited")
                if attempt < attempts - 1:
                    await asyncio.sleep(20)  # https://console.groq.com/docs/rate-limits
            except Exception as e:
                logger.warning("%s failed: %s", name, e)
                errors.append(f"{name}: {e}")
                break
    raise LLMError(", ".join(errors))


async def ask_llm_text(task, messages, max_tokens):
    """Plain text answer (no JSON schema) for a list of chat messages. Returns (text, "provider:model")."""
    errors = []
    for name, client, model in get_providers(task):
        try:
            resp = await client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=max_tokens,  # reasoning models count their thinking in this too
                reasoning_effort="low",
            )
            text = (resp.choices[0].message.content or "").strip()
            if not text:
                raise LLMError("empty reply")
            return text, f"{name}:{model}"
        except Exception as e:
            logger.warning("%s chat failed: %s", name, e)
            errors.append(f"{name}: {e}")
    raise LLMError(", ".join(errors))
