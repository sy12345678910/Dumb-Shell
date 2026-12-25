import json
import uuid
from typing import Any

from pydantic_ai.messages import ToolCallPart, ToolReturnPart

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
        requires_input=any(
            marker in key.lower() for key in args for marker in SECRET_ARG_MARKERS
        ),
    )


def build_prompt_response(
    session_id: str,
    result: Any,
    output: Any | None = None,
) -> PromptResponse:
    """Build a PromptResponse directly from a Pydantic AI run or stream result."""
    calls: dict[str, ToolCallPart] = {}
    actions: list[dict[str, Any]] = []
    content_parts: list[str] = []
    errors: list[str] = []

    resolved_output = output if output is not None else getattr(result, "output", None)
    if isinstance(resolved_output, str):
        if resolved_output.strip():
            content_parts.append(resolved_output)
    elif resolved_output is not None:
        content_parts.append(json.dumps(resolved_output, ensure_ascii=False, default=str))

    for message in result.new_messages():
        for part in message.parts:
            if isinstance(part, ToolCallPart):
                calls[part.tool_call_id] = part
            elif isinstance(part, ToolReturnPart):
                item = _tool_result_item(part.tool_name, calls.get(part.tool_call_id), part.content)
                actions.append(item)
                if item.get("error"):
                    errors.append(str(item["error"]))
                text = item["result"]
                if isinstance(text, str):
                    if text.strip():
                        content_parts.append(text)
                elif text is not None:
                    content_parts.append(json.dumps(text, ensure_ascii=False, default=str))

    return PromptResponse(
        session_id=session_id,
        content="\n".join(content_parts),
        action_json=json.dumps(actions, ensure_ascii=False, default=str),
        error="; ".join(errors) if errors else None,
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
