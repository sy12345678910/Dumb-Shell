import dataclasses
import json
from typing import Any

from pydantic_ai.messages import ModelRequest, ToolReturnPart

MAX_TOOL_RETURN_CHARS = 4000
_TRUNCATION_NOTE = "\n…[truncated]"


def _as_text(content: object) -> str:
    """Tool results are usually dicts or lists: measure what the model receives."""
    if isinstance(content, str):
        return content
    return json.dumps(content, ensure_ascii=False, default=str)


class SessionHistoryStore:
    """Keeps the last N messages per chat session.

    `record()` replaces the stored tail because `result.all_messages()`
    from Pydantic AI already contains the previous history. Tool returns
    are length-capped: outputs like directory listings or `ps aux` would
    otherwise be resent on every turn and overflow the model's context.
    """

    def __init__(self, max_messages: int = 8) -> None:
        self.max_messages = max_messages
        self._sessions: dict[str, list[Any]] = {}

    @property
    def max_messages(self) -> int:
        return self._max_messages

    @max_messages.setter
    def max_messages(self, value: int) -> None:
        if value < 1:
            raise ValueError("max_messages must be >= 1")
        self._max_messages = value

    def get(self, session_id: str) -> list[Any]:
        return list(self._sessions.get(session_id, ()))

    def clear(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def record(self, session_id: str, messages: list[Any]) -> None:
        trimmed = list(messages)[-self._max_messages :]
        trimmed = [self._truncate_tool_returns(m) for m in trimmed]
        self._sessions[session_id] = self._strip_orphaned_tool_returns(trimmed)

    @staticmethod
    def _truncate_tool_returns(message: Any) -> Any:
        parts = getattr(message, "parts", None)
        if not isinstance(message, ModelRequest) or not parts:
            return message
        new_parts = []
        changed = False
        for part in parts:
            content = _as_text(part.content) if isinstance(part, ToolReturnPart) else ""
            if isinstance(part, ToolReturnPart) and len(content) > MAX_TOOL_RETURN_CHARS:
                new_parts.append(
                    dataclasses.replace(
                        part,
                        content=content[:MAX_TOOL_RETURN_CHARS] + _TRUNCATION_NOTE,
                    )
                )
                changed = True
            else:
                new_parts.append(part)
        if not changed:
            return message
        return dataclasses.replace(message, parts=new_parts)

    @staticmethod
    def _strip_orphaned_tool_returns(messages: list[Any]) -> list[Any]:
        """Drop leading ToolReturnParts whose ToolCallPart fell outside the
        trimmed window, so history never starts mid tool call/return pair."""
        while messages:
            first = messages[0]
            parts = getattr(first, "parts", None)
            if not isinstance(first, ModelRequest) or not parts:
                break
            leading = 0
            while leading < len(parts) and isinstance(parts[leading], ToolReturnPart):
                leading += 1
            if leading == 0:
                break
            if leading == len(parts):
                messages.pop(0)
                continue
            messages[0] = dataclasses.replace(first, parts=list(parts)[leading:])
            break
        return messages
