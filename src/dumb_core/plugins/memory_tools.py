from __future__ import annotations

from typing import Any

from pydantic_ai import RunContext

from dumb_core.agent_factory import EngineDeps
from dumb_core.plugins._toolkit import system_tool
from shared.memory_schemas import MemoryEntrySchema


def _memory_unavailable() -> dict[str, Any]:
    return {"error": "Long-term memory is unavailable"}


def _entry_to_dict(entry: MemoryEntrySchema) -> dict[str, Any]:
    return {
        "id": entry.id,
        "content": entry.content,
        "session_id": entry.session_id,
        "created_at": entry.created_at.isoformat(),
    }


@system_tool()
async def remember_fact(
    ctx: RunContext[EngineDeps], fact: str
) -> dict[str, Any]:
    """Save a fact about the user or their environment to long-term memory.
    Use for preferences, names, paths, projects — anything worth remembering
    across chat sessions."""
    memory = ctx.deps.memory
    if memory is None or not fact.strip():
        return _memory_unavailable()
    entry = await memory.remember(fact, session_id=ctx.deps.session_id)
    return {"remembered": True, "memory": _entry_to_dict(entry)}


@system_tool()
async def recall_memories(
    ctx: RunContext[EngineDeps], query: str = ""
) -> list[dict[str, Any]]:
    """Search long-term memory. Pass a keyword to filter by content,
    or leave empty to list all remembered facts."""
    memory = ctx.deps.memory
    if memory is None:
        return [{"error": "Long-term memory is unavailable"}]
    entries = await memory.recall(query)
    return [_entry_to_dict(e) for e in entries]


@system_tool()
async def forget_memory(
    ctx: RunContext[EngineDeps], memory_id: int
) -> dict[str, Any]:
    """Delete a long-term memory entry by its id."""
    memory = ctx.deps.memory
    if memory is None:
        return _memory_unavailable()
    deleted = await memory.forget(memory_id)
    return {"deleted": deleted, "memory_id": memory_id}
