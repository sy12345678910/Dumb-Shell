from pydantic_ai.messages import (
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)

from dumb_core.session_history import MAX_TOOL_RETURN_CHARS, SessionHistoryStore


def _tool_exchange(content: str) -> list:
    return [
        ModelResponse(
            parts=[ToolCallPart(tool_name="list_files", args={}, tool_call_id="c1")]
        ),
        ModelRequest(
            parts=[ToolReturnPart(tool_name="list_files", content=content, tool_call_id="c1")]
        ),
        ModelResponse(parts=[TextPart(content="done")]),
    ]


def test_record_truncates_large_tool_returns() -> None:
    store = SessionHistoryStore()
    big = "x" * (MAX_TOOL_RETURN_CHARS + 500)
    messages = _tool_exchange(big)

    store.record("s1", messages)

    stored = store.get("s1")
    content = stored[1].parts[0].content
    assert content.startswith("x" * MAX_TOOL_RETURN_CHARS)
    assert content.endswith("[truncated]")
    assert len(content) < len(big)
    # The original message objects must not be mutated.
    assert messages[1].parts[0].content == big


def test_record_keeps_small_tool_returns() -> None:
    store = SessionHistoryStore()
    messages = _tool_exchange("small output")

    store.record("s1", messages)

    assert store.get("s1")[1].parts[0].content == "small output"


def test_record_leaves_non_request_messages_alone() -> None:
    store = SessionHistoryStore()
    messages = [
        ModelRequest(parts=[UserPromptPart(content="hi")]),
        ModelResponse(parts=[TextPart(content="hello")]),
    ]

    store.record("s1", messages)

    assert store.get("s1") == messages
