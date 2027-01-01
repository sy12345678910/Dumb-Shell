"""Forwards text deltas of every model response in an agent run."""

from collections.abc import AsyncIterable, Awaitable, Callable

from pydantic_ai import RunContext
from pydantic_ai.messages import (
    AgentStreamEvent,
    PartDeltaEvent,
    PartStartEvent,
    TextPart,
    TextPartDelta,
)

_SEGMENT_SEPARATOR = "\n\n"


class TextStreamForwarder:
    """`event_stream_handler` for `Agent.run`.

    Text written before a tool call is streamed like any other text; the run
    goes on until the model has seen the tool result and answered.
    """

    def __init__(self, emit: Callable[[str], Awaitable[None]]) -> None:
        self._emit = emit
        self._has_text = False

    async def __call__(
        self, _ctx: RunContext[object], events: AsyncIterable[AgentStreamEvent]
    ) -> None:
        separator = _SEGMENT_SEPARATOR if self._has_text else ""
        async for event in events:
            if isinstance(event, PartStartEvent) and isinstance(event.part, TextPart):
                delta = event.part.content
            elif isinstance(event, PartDeltaEvent) and isinstance(event.delta, TextPartDelta):
                delta = event.delta.content_delta
            else:
                continue
            if delta:
                await self._emit(separator + delta)
                separator = ""
                self._has_text = True
