from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    # everything said after the nudge, oldest first
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)

    @field_validator("messages")
    @classmethod
    def check_last_message(cls, messages):
        if messages[-1].role != "user":
            raise ValueError("the last message has to be from the user")
        return messages


class ChatResponse(BaseModel):
    reply: str
    model: str
