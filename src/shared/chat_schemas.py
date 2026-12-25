from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ChatSessionSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int | None = None
    session_id: str
    title: str | None = None
    model_name: str | None = None
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)


class ChatMessageSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int | None = None
    session_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    model_name: str | None = None
    actions_json: str | None = None
    created_at: datetime = Field(default_factory=_utc_now)
