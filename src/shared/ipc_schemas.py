from typing import Optional
from pydantic import BaseModel, ConfigDict

class _IPCBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

class PromptRequest(_IPCBase):
    session_id: str
    text: str
    model_name: str
    provider: str

class ProgressPayload(_IPCBase):
    session_id: str
    stage: str
    message: str
    
class ApprovalRequestPayload(_IPCBase):
    action_id: str
    action_name: str
    args_json: str = "{}"
    
class PromptResponse(_IPCBase):
    session_id: str
    content: str
    action_json: str = "[]"
    error: Optional[str]