"""Pure parsers for Hyprland IPC JSON payloads — no I/O."""

import json

from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema


def parse_workspaces(data: list, active: dict | None) -> list[WorkspaceSchema]:
    active_id = active.get("id") if isinstance(active, dict) else None
    return [
        WorkspaceSchema(
            id=int(w["id"]),
            name=str(w.get("name", w["id"])),
            is_active=w.get("id") == active_id,
            window_count=int(w.get("windows", 0)),
        )
        for w in data
        if isinstance(w.get("id"), int)
    ]


def parse_clients(data: list) -> list[WindowSchema]:
    windows: list[WindowSchema] = []
    for client in data:
        workspace = client.get("workspace") or {}
        workspace_id = workspace.get("id")
        if not isinstance(workspace_id, int):
            continue
        windows.append(
            WindowSchema(
                id=str(client.get("address", "")),
                app_id=str(client.get("class", "")),
                title=str(client.get("title", "")),
                workspace_id=workspace_id,
                is_focused=client.get("focusHistoryID") == 0,
                is_fullscreen=bool(client.get("fullscreen") or client.get("fakeFullscreen")),
            )
        )
    return windows


def parse_active_window(data: dict | list | str | None) -> WindowSchema | None:
    if not isinstance(data, dict) or not data.get("address"):
        return None
    return parse_clients([data])[0]


def _ids_from_data(data: object, event_type: str) -> tuple[int | None, str | None]:
    workspace_id = None
    window_id = None
    if isinstance(data, dict):
        ws = data.get("workspace")
        if isinstance(ws, dict) and isinstance(ws.get("id"), int):
            workspace_id = ws["id"]
        elif isinstance(data.get("id"), int) and event_type == "workspace":
            workspace_id = data["id"]
        address = data.get("address")
        if isinstance(address, str):
            window_id = address
    return workspace_id, window_id


def _parse_json_event(payload: dict) -> WmEventSchema:
    event_type = str(payload.get("event", "unknown"))
    workspace_id, window_id = _ids_from_data(payload.get("data"), event_type)
    return WmEventSchema(event_type=event_type, workspace_id=workspace_id, window_id=window_id)


def _parse_text_event(line: str) -> WmEventSchema | None:
    if ">>" not in line:
        return None
    name, _, rest = line.partition(">>")
    workspace_id = None
    window_id = None
    if rest.isdigit():
        workspace_id = int(rest)
    elif "address:" in rest:
        window_id = rest.split("address:", 1)[1].split(",", 1)[0].strip() or None
    return WmEventSchema(
        event_type=name.strip() or "unknown",
        workspace_id=workspace_id,
        window_id=window_id,
    )


def parse_event_line(line: str) -> WmEventSchema | None:
    """Parse a `.socket2.sock` event line (`event>>payload` or JSON)."""
    line = line.strip()
    if not line:
        return None
    if line.startswith("{"):
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            return None
        return _parse_json_event(payload) if isinstance(payload, dict) else None
    return _parse_text_event(line)
