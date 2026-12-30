from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field

from shared.dynamic_types import JsonObject


def _utc_now() -> datetime:
    return datetime.now(UTC)


class UndoEntrySchema(BaseModel):
    """A single agent action record stored in `undo_history`."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    created_at: datetime = Field(default_factory=_utc_now)
    tool_name: str = Field(min_length=1)
    summary: str
    reversible: bool
    blob_path: str | None = None
    restore_payload: JsonObject = Field(default_factory=dict)
    is_reverted: bool = False
