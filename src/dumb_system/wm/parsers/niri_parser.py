"""Pure parsers for Niri IPC JSON payloads — no I/O."""

import json

from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema

_WINDOW_EVENT_HINTS = ("window",)
_WORKSPACE_EVENT_HINTS = ("workspace",)


def window_id(raw: str) -> int | None:
    try:
        return int(raw)
    except ValueError:
        return None


def parse_workspace(raw: dict, windows: list[WindowSchema]) -> WorkspaceSchema:
    ws_id = int(raw["id"])
    return WorkspaceSchema(
        id=ws_id,
        name=str(raw.get("name") or raw.get("idx") or ws_id),
        is_active=bool(raw.get("is_active") or raw.get("is_focused")),
        window_count=sum(1 for w in windows if w.workspace_id == ws_id),
    )


def parse_window(raw: dict) -> WindowSchema | None:
    if not isinstance(raw.get("id"), int):
        return None
    workspace_id = raw.get("workspace_id")
    return WindowSchema(
        id=str(raw["id"]),
        app_id=str(raw.get("app_id") or ""),
        title=str(raw.get("title") or ""),
        workspace_id=workspace_id if isinstance(workspace_id, int) else -1,
        is_focused=bool(raw.get("is_focused")),
        # niri does not expose a fullscreen flag over IPC.
        is_fullscreen=False,
    )


def _event_id(payload: dict, key: str) -> int | None:
    value = payload.get(key)
    if isinstance(value, dict):
        value = value.get("id")
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def parse_event(line: str) -> WmEventSchema | None:
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or len(data) != 1:
        return None
    name, payload = next(iter(data.items()))
    if name in ("Ok", "Err"):
        return None
    lowered = name.lower()
    event_type = (
        "window"
        if any(h in lowered for h in _WINDOW_EVENT_HINTS)
        else ("workspace" if any(h in lowered for h in _WORKSPACE_EVENT_HINTS) else name)
    )
    workspace_id: int | None = None
    window_id_value: str | None = None
    if isinstance(payload, dict):
        if event_type == "window":
            found = _event_id(payload, "id")
            window_id_value = str(found) if found is not None else None
        elif event_type == "workspace":
            found = _event_id(payload, "id") or _event_id(payload, "workspace_id")
            workspace_id = found
    return WmEventSchema(
        event_type=event_type, workspace_id=workspace_id, window_id=window_id_value
    )
