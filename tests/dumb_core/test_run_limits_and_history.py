"""History size and restore, tool errors next to an answer, and the run deadline."""

import asyncio

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel

from dumb_core import engine as engine_module
from dumb_core.agent_config import AgentRuntimeConfig
from dumb_core.engine import DumbCoreEngine
from dumb_core.session_history import MAX_TOOL_RETURN_CHARS, SessionHistoryStore
from shared.chat_schemas import ChatMessageSchema
from shared.ipc_schemas import PromptRequest


def _engine(model, **kwargs) -> DumbCoreEngine:
    engine = DumbCoreEngine(**kwargs)
    engine._factory._resolve_model = lambda: FunctionModel(stream_function=model)  # type: ignore[method-assign]
    return engine


def _request(text: str = "now") -> PromptRequest:
    return PromptRequest(session_id="s", text=text, model_name="m")


def test_large_structured_tool_result_is_truncated() -> None:
    store = SessionHistoryStore(max_messages=8)
    part = ToolReturnPart(
        tool_name="t", content=[{"pid": i} for i in range(2000)], tool_call_id="c"
    )
    store.record("s", [ModelRequest([UserPromptPart("list")]), ModelRequest([part])])

    (stored,) = store.get("s")[-1].parts
    assert len(stored.content) < MAX_TOOL_RETURN_CHARS + 50


async def test_history_is_restored_without_the_current_prompt() -> None:
    seen: list[str] = []

    async def model(messages: list[ModelMessage], info: AgentInfo):
        seen.extend(str(p.content) for m in messages for p in m.parts)
        yield "ok"

    limits: list[int] = []

    async def load(_session_id: str, limit: int) -> list[ChatMessageSchema]:
        limits.append(limit)
        rows = [("user", "before"), ("assistant", "answer"), ("user", "now")]
        return [ChatMessageSchema(session_id="s", role=r, content=c) for r, c in rows]

    await _engine(model, load_messages=load).run(_request())

    assert seen == ["before", "answer", "now"]
    # The default history_limit of 50, plus the stored copy of the current prompt.
    assert limits == [51]


async def test_run_stops_before_the_caller_times_out(monkeypatch) -> None:
    async def model(messages: list[ModelMessage], info: AgentInfo):
        await asyncio.sleep(30)
        yield "late"

    engine = _engine(model)

    async def load_config() -> AgentRuntimeConfig:
        return AgentRuntimeConfig("m", "ollama", 0.7, 50, reply_timeout_seconds=1)

    monkeypatch.setattr(engine, "_load_config", load_config)
    monkeypatch.setattr(engine_module, "_REPLY_MARGIN_SECONDS", 0.8)

    response = await asyncio.wait_for(engine.run(_request()), timeout=5)

    assert response.error == "The request exceeded the time limit"
