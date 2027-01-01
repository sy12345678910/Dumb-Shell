import json
import uuid
from typing import Any

from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart, ToolReturnPart

from dumb_core.agent_factory import SECRET_ARG_MARKERS, mask_secret_args
from shared.ipc_schemas import ApprovalRequestPayload, PromptResponse


def parse_approval_request(
    action_name: str,
    args: dict[str, Any],
    session_id: str,
) -> ApprovalRequestPayload:
    return ApprovalRequestPayload(
        session_id=session_id,
        action_id=uuid.uuid4().hex,
        action_name=action_name,
        args_json=json.dumps(mask_secret_args(args), ensure_ascii=False, default=str),
        requires_input=any(marker in key.lower() for key in args for marker in SECRET_ARG_MARKERS),
    )


def build_prompt_response(session_id: str, result: Any) -> PromptResponse:
    """Build a PromptResponse from a finished Pydantic AI run.

    Content is the text of every model response in the run, so text written
    before a tool call (already streamed to the UI) is kept in the final message.
    """
    calls: dict[str, ToolCallPart] = {}
    actions: list[dict[str, Any]] = []
    content_parts: list[str] = []
    errors: list[str] = []

    for message in result.new_messages():
        if isinstance(message, ModelResponse):
            text = "".join(part.content for part in message.parts if isinstance(part, TextPart))
            if text.strip():
                content_parts.append(text)
        for part in message.parts:
            if isinstance(part, ToolCallPart):
                calls[part.tool_call_id] = part
            elif isinstance(part, ToolReturnPart):
                item = _tool_result_item(part.tool_name, calls.get(part.tool_call_id), part.content)
                actions.append(item)
                if item.get("error"):
                    errors.append(str(item["error"]))

    return PromptResponse(
        session_id=session_id,
        content="\n\n".join(content_parts),
        action_json=json.dumps(actions, ensure_ascii=False, default=str),
        # The UI drops the answer when `error` is set, so report tool errors there
        # only if there is no answer; `action_json` always carries them.
        error="; ".join(errors) if errors and not content_parts else None,
    )


def _tool_result_item(tool_name: str, call: ToolCallPart | None, content: Any) -> dict[str, Any]:
    args: Any = call.args if call is not None else {}
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            args = {"raw": args}
    item: dict[str, Any] = {
        "action_name": tool_name,
        "args": mask_secret_args(args) if isinstance(args, dict) else args,
        "result": content,
    }
    if isinstance(content, dict) and content.get("error"):
        item["error"] = content["error"]
    return item
