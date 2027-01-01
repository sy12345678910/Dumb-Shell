"""Text before a tool call must not end the run."""

from pydantic_ai import RunContext
from pydantic_ai.messages import ModelMessage, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from dumb_core.agent_factory import EngineDeps
from dumb_core.engine import DumbCoreEngine
from dumb_core.plugins._toolkit import system_tool
from shared.ipc_schemas import PromptRequest


@system_tool()
async def read_magic_number(ctx: RunContext[EngineDeps]) -> int:
    """Read the magic number."""
    return 42


def _returns(messages: list[ModelMessage]) -> dict[str, object]:
    return {
        part.tool_name: part.content
        for message in messages
        for part in message.parts
        if isinstance(part, ToolReturnPart)
    }


async def _model(messages: list[ModelMessage], info: AgentInfo):
    returns = _returns(messages)
    if "read_magic_number" in returns:
        yield f"It is {returns['read_magic_number']}."
    elif "search_tools" in returns:
        yield {0: DeltaToolCall(name="read_magic_number", json_args="{}")}
    else:
        # Tools are deferred: the preamble comes with the search for them.
        yield "Let me check."
        args = '{"queries": ["magic number"]}'
        yield {1: DeltaToolCall(name="search_tools", json_args=args)}


async def test_preamble_then_tool_then_final_answer() -> None:
    chunks: list[str] = []
    engine = DumbCoreEngine(
        tools=[read_magic_number],
        on_stream_chunk=lambda _session, delta: chunks.append(delta),
    )
    engine._factory._resolve_model = lambda: FunctionModel(stream_function=_model)  # type: ignore[method-assign]

    response = await engine.run(PromptRequest(session_id="s", text="number?", model_name="m"))

    assert response.content == "Let me check.\n\nIt is 42."
    assert response.error is None
    assert "".join(chunks) == "Let me check.\n\nIt is 42."


def test_frequent_tools_stay_visible_and_rest_are_deferred() -> None:
    from dumb_core.agent_factory import AgentFactory
    from dumb_core.plugins import memory_tools, wm

    factory = AgentFactory("m", "ollama")
    factory.add_tools([read_magic_number, memory_tools.remember_fact, wm.get_windows])

    deferred = factory._deferred_tool_names()
    assert "remember_fact" not in deferred
    assert "read_magic_number" in deferred
    assert "get_windows" in deferred
