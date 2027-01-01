"""Rebuilds model history from a stored chat, for use after a daemon restart."""

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    UserPromptPart,
)

from shared.chat_schemas import ChatMessageSchema


def restore_history(
    stored: list[ChatMessageSchema], prompt: str, max_messages: int
) -> list[ModelMessage]:
    """Convert the last `max_messages` stored messages, without the current prompt.

    The UI saves the prompt concurrently with sending it, so it may or may not
    be the last stored message.
    """
    if stored and stored[-1].role == "user" and stored[-1].content == prompt.strip():
        stored = stored[:-1]
    history: list[ModelMessage] = []
    for message in stored[-max_messages:]:
        if message.role == "user":
            history.append(ModelRequest(parts=[UserPromptPart(content=message.content)]))
        elif message.role == "assistant":
            history.append(ModelResponse(parts=[TextPart(content=message.content)]))
    return history
