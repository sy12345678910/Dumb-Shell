from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field


def _utc_now() -> datetime:
    return datetime.now(UTC)


class MemoryEntrySchema(BaseModel):
    """A single long-term memory fact persisted in chat.db."""

    model_config = ConfigDict(extra="forbid")

    id: int | None = None
    content: str = Field(min_length=1)
    session_id: str | None = None
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)
