from pydantic import BaseModel, ConfigDict


class _WmBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WorkspaceSchema(_WmBase):
    id: int
    name: str
    is_active: bool = False
    window_count: int = 0


class WindowSchema(_WmBase):
    id: str
    app_id: str
    title: str
    workspace_id: int
    is_focused: bool = False
    is_fullscreen: bool = False
    icon: str = ""


class WmEventSchema(_WmBase):
    event_type: str
    workspace_id: int | None = None
    window_id: str | None = None
