from types import SimpleNamespace

import pytest

from dumb_core.agent_config import AgentConfigStore, AgentRuntimeConfig
from dumb_core.agent_factory import EngineDeps, _memory_instructions
from dumb_core.long_term_memory import LongTermMemory
from dumb_core.plugins.memory_tools import (
    forget_memory,
    recall_memories,
    remember_fact,
)
from shared.memory_schemas import MemoryEntrySchema
from shared.settings_schemas import SettingsSchema


class _StubDbClient:
    """In-memory stand-in for DumbDbClient covering memory + settings."""

    def __init__(self) -> None:
        self.memories: list[MemoryEntrySchema] = []
        self.settings = SettingsSchema()
        self.fail = False
        self._next_id = 1

    def _maybe_fail(self) -> None:
        if self.fail:
            raise RuntimeError("dbus down")

    async def list_memories(self) -> list[MemoryEntrySchema]:
        self._maybe_fail()
        return list(self.memories)

    async def add_memory(self, entry: MemoryEntrySchema) -> MemoryEntrySchema:
        self._maybe_fail()
        stored = entry.model_copy(update={"id": self._next_id})
        self._next_id += 1
        self.memories.append(stored)
        return stored

    async def delete_memory(self, memory_id: int) -> bool:
        self._maybe_fail()
        for i, entry in enumerate(self.memories):
            if entry.id == memory_id:
                self.memories.pop(i)
                return True
        return False

    async def load_settings(self) -> SettingsSchema:
        self._maybe_fail()
        return self.settings

    async def close(self) -> None:
        pass


def _ctx(memory: LongTermMemory | None, session_id: str = "sess-1"):
    deps = EngineDeps(session_id=session_id, memory=memory)
    return SimpleNamespace(deps=deps)


@pytest.mark.asyncio
async def test_long_term_memory_crud_and_recall():
    client = _StubDbClient()
    memory = LongTermMemory(client=client)  # type: ignore[arg-type]

    saved = await memory.remember("User prefers dark theme", session_id="s1")
    assert saved.id == 1
    await memory.remember("Project uses Python 3.13", session_id="s1")

    all_entries = await memory.entries()
    assert len(all_entries) == 2

    dark = await memory.recall("dark")
    assert [e.content for e in dark] == ["User prefers dark theme"]
    assert len(await memory.recall("")) == 2

    assert await memory.forget(saved.id) is True
    assert len(await memory.entries()) == 1
    assert await memory.forget(999) is False


@pytest.mark.asyncio
async def test_render_instructions_empty_and_populated():
    client = _StubDbClient()
    memory = LongTermMemory(client=client)  # type: ignore[arg-type]

    # Even with no stored facts the model must learn that remember_fact
    # exists, otherwise the memories table could never become non-empty.
    empty = await memory.render_instructions()
    assert empty is not None and "remember_fact" in empty

    await memory.remember("User name is Sasha")
    text = await memory.render_instructions()
    assert text is not None
    assert "User name is Sasha" in text
    assert "remember_fact" in text


@pytest.mark.asyncio
async def test_render_instructions_survives_db_failure():
    client = _StubDbClient()
    client.fail = True
    memory = LongTermMemory(client=client)  # type: ignore[arg-type]

    text = await memory.render_instructions()
    assert text is not None and "remember_fact" in text


@pytest.mark.asyncio
async def test_agent_config_load_and_fallback():
    client = _StubDbClient()
    store = AgentConfigStore(client=client)  # type: ignore[arg-type]

    defaults = await store.load()
    assert defaults == AgentRuntimeConfig(
        model_name="gemma4:e4b",
        provider="ollama",
        temperature=0.7,
        history_limit=50,
    )

    client.settings = SettingsSchema(
        default_model="qwen3", temperature=0.2, history_limit=20
    )
    loaded = await store.load()
    assert loaded.model_name == "qwen3"
    assert loaded.temperature == pytest.approx(0.2)
    assert loaded.history_limit == 20

    client.fail = True
    assert (await store.load()).model_name == "qwen3"


@pytest.mark.asyncio
async def test_memory_instructions_dynamic():
    client = _StubDbClient()
    memory = LongTermMemory(client=client)  # type: ignore[arg-type]

    assert await _memory_instructions(_ctx(None)) is None

    empty_text = await _memory_instructions(_ctx(memory))
    assert empty_text is not None and "remember_fact" in empty_text

    await memory.remember("Likes terse answers")
    text = await _memory_instructions(_ctx(memory))
    assert text is not None and "Likes terse answers" in text


@pytest.mark.asyncio
async def test_memory_tools_roundtrip():
    client = _StubDbClient()
    memory = LongTermMemory(client=client)  # type: ignore[arg-type]
    ctx = _ctx(memory, session_id="sess-42")

    result = await remember_fact(ctx, "Works night shifts")
    assert result["remembered"] is True
    assert result["memory"]["session_id"] == "sess-42"

    found = await recall_memories(ctx, "night")
    assert len(found) == 1 and found[0]["content"] == "Works night shifts"

    deleted = await forget_memory(ctx, result["memory"]["id"])
    assert deleted["deleted"] is True
    assert await recall_memories(ctx) == []


@pytest.mark.asyncio
async def test_memory_tools_without_memory():
    ctx = _ctx(None)

    assert "error" in await remember_fact(ctx, "fact")
    assert "error" in (await recall_memories(ctx))[0]
    assert "error" in await forget_memory(ctx, 1)
