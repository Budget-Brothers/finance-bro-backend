from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"] = Field(
        description='"user" for what they typed, "assistant" for an earlier reply from this endpoint')
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    # shows up as the example on /docs
    model_config = ConfigDict(json_schema_extra={"examples": [{"messages": [
        {"role": "user", "content": "But they're on sale, should I just get them?"},
        {"role": "assistant", "content": "I get the sale vibe, but the $84.00 headphones would still put you "
                                         "$32.00 over your monthly budget. It's up to you!"},
        {"role": "user", "content": "How much do I have left this month?"},
    ]}]})

    # everything said after the nudge, oldest first
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)

    @field_validator("messages")
    @classmethod
    def check_last_message(cls, messages):
        if messages[-1].role != "user":
            raise ValueError("the last message has to be from the user")
        return messages


class ChatResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [
        {"reply": "You've got $52.00 left in your monthly budget.", "model": "groq:openai/gpt-oss-120b"},
    ]})

    reply: str
    model: str  # which LLM wrote it, just for info. don't send it back
