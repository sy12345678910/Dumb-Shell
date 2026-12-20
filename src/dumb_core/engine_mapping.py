import json
import uuid
from collections.abc import Mapping
from typing import Any

from aifunckit.events import ProgressEvent

from shared.ipc_schemas import ProgressPayload, PromptResponse, ApprovalRequestPayload

_STATUS_LABELS = {
    "running": "Виконується",
    "started": "Почав роботу",
    "completed": "Завершено",
    "success": "Завершено",
    "failed": "Не вдалося виконати",
    "error": "Помилка",
    "timed_out": "Час очікування вичерпано",
    "rejected": "Відхилено",
}


def parse_progress_event(
    session_id: str,
    event: ProgressEvent,
    action_descriptions: Mapping[str, str] | None = None,
) -> ProgressPayload:
    status = str(event.status.value if hasattr(event.status, "value") else event.status)
    normalized_status = status.lower().rsplit(".", maxsplit=1)[-1]
    status_label = _STATUS_LABELS.get(normalized_status, normalized_status.capitalize())
    action_key = event.action_name.rsplit(".", maxsplit=1)[-1]
    task_description = (action_descriptions or {}).get(event.action_name)
    if not task_description:
        task_description = (action_descriptions or {}).get(action_key)
    task_description = task_description or action_key.replace("_", " ").capitalize()
    detail = (event.message or "").strip()
    percent = int(round(event.progress * 100)) if event.progress <= 1.0 else int(event.progress)
    message = f"{status_label}: {detail or task_description}"
    message += f" ({percent}%)"
    return ProgressPayload(
        session_id=session_id,
        stage=status,
        message=message,
    )

def parse_approval_request(
    action_name: str,
    args: dict[str, Any],
) -> ApprovalRequestPayload:
    return ApprovalRequestPayload(
        action_id=uuid.uuid4().hex,
        action_name=action_name,
        args_json=json.dumps(args, ensure_ascii=False, default=str),
    )

def parse_engine_results(
    session_id: str,
    results: list[Any],
) -> PromptResponse:
    content_parts: list[str] = []
    actions: list[dict[str, Any]] = []
    errors: list[str] = []

    for item in results:
        if not isinstance(item, dict) and all(
            hasattr(item, field) for field in ("action_name", "args", "result")
        ):
            item = {
                "action_name": item.action_name,
                "plugin_name": item.plugin_name,
                "args": item.args,
                "result": item.result,
            }

        if not isinstance(item, dict):
            content_parts.append(str(item))
            continue

        if item.get("error"):
            errors.append(str(item["error"]))

        text = (
            item.get("content")
            or item.get("response")
            or item.get("message")
            or item.get("output")
            or item.get("result")
        )
        if text is not None and str(text).strip():
            content_parts.append(
                text if isinstance(text, str) else json.dumps(text, ensure_ascii=False, indent=2, default=str)
            )

        if "action" in item or "action_name" in item or "tool" in item:
            actions.append(item)

    return PromptResponse(
        session_id=session_id,
        content="\n".join(content_parts),
        action_json=json.dumps(actions, ensure_ascii=False, default=str),
        error="; ".join(errors) if errors else None,
    )
