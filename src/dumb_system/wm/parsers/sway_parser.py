"""Pure i3-ipc protocol helpers and tree/event parsers — no I/O."""

import struct
import sys

from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema

_MAGIC = b"i3-ipc"
_END = "<" if sys.byteorder == "little" else ">"
_HEADER = struct.Struct(f"{_END}6sII")

TYPE_COMMAND = 0
TYPE_GET_WORKSPACES = 1
TYPE_SUBSCRIBE = 2
TYPE_GET_TREE = 4

EVENT_WINDOW = 0
EVENT_WORKSPACE = 1
EVENT_OUTPUT = 2
EVENT_MODE = 3
EVENT_BINDING = 4
EVENT_TICK = 5
_EVENT_NAMES = {
    EVENT_WINDOW: "window",
    EVENT_WORKSPACE: "workspace",
    EVENT_OUTPUT: "output",
    EVENT_MODE: "mode",
    EVENT_BINDING: "binding",
    EVENT_TICK: "tick",
}

SUBSCRIBE_EVENTS = ["window", "workspace", "output", "mode", "binding", "tick"]

HEADER_SIZE = 14


def encode_message(msg_type: int, payload: bytes = b"") -> bytes:
    return _HEADER.pack(_MAGIC, len(payload), msg_type) + payload


def decode_header(header: bytes) -> tuple[int, int]:
    magic, length, msg_type = _HEADER.unpack(header)
    if magic != _MAGIC:
        raise ValueError("Invalid i3-ipc magic")
    return msg_type, length


def parse_tree(data: dict) -> tuple[list[WorkspaceSchema], list[WindowSchema]]:
    """Walk an i3 GET_TREE reply into workspaces (with window counts) and windows."""
    workspaces: dict[int, WorkspaceSchema] = {}
    windows: list[WindowSchema] = []

    def visit(node: dict, workspace_num: int | None) -> None:
        node_type = node.get("type")
        if node_type == "workspace":
            num = node.get("num")
            if isinstance(num, int):
                workspace_num = num
                workspaces.setdefault(
                    num,
                    WorkspaceSchema(
                        id=num,
                        name=str(node.get("name", num)),
                        is_active=bool(node.get("focused")),
                    ),
                )
        props = node.get("window_properties") or {}
        is_window = (
            node.get("window") is not None
            or bool(node.get("app_id"))
            or bool(props.get("class"))
            or bool(props.get("instance"))
        )
        if is_window and workspace_num is not None:
            windows.append(
                WindowSchema(
                    id=str(node.get("id", "")),
                    app_id=(
                        node.get("app_id")
                        or props.get("class")
                        or props.get("instance")
                        or ""
                    ),
                    title=props.get("title") or str(node.get("name", "")),
                    workspace_id=workspace_num,
                    is_focused=bool(node.get("focused")),
                    is_fullscreen=bool(node.get("fullscreen_mode")),
                )
            )
        for child in node.get("nodes", []) + node.get("floating_nodes", []):
            visit(child, workspace_num)

    visit(data, None)
    for window in windows:
        ws = workspaces.get(window.workspace_id)
        if ws is not None:
            ws.window_count += 1
    return list(workspaces.values()), windows


def event_from_message(msg_type: int, payload: dict) -> WmEventSchema | None:
    name = _EVENT_NAMES.get(msg_type)
    if name is None:
        return None
    workspace_id = None
    window_id = None
    if msg_type == EVENT_WORKSPACE:
        current = payload.get("current") or {}
        num = current.get("num")
        workspace_id = num if isinstance(num, int) else None
    elif msg_type == EVENT_WINDOW:
        container = payload.get("container") or {}
        window_id = str(container.get("id", "")) or None
        change = payload.get("change")
        if isinstance(change, str):
            name = f"window_{change}"
    return WmEventSchema(
        event_type=name, workspace_id=workspace_id, window_id=window_id
    )
