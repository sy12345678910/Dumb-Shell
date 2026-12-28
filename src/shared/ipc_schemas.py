from pydantic import BaseModel, ConfigDict


class _IPCBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PromptRequest(_IPCBase):
    session_id: str
    text: str
    model_name: str
    provider: str = "ollama"


class ProgressPayload(_IPCBase):
    session_id: str
    stage: str
    message: str


class ApprovalRequestPayload(_IPCBase):
    session_id: str
    action_id: str
    action_name: str
    args_json: str = "{}"
    requires_input: bool = False


class PromptResponse(_IPCBase):
    session_id: str
    content: str
    action_json: str = "[]"
    error: str | None = None


class ChatCreateRequest(_IPCBase):
    session_id: str | None = None
    title: str | None = None
    model_name: str | None = None


class ChatUpdateRequest(_IPCBase):
    session_id: str
    title: str | None = None
    model_name: str | None = None
