from pydantic import BaseModel, Field


class AppearanceState(BaseModel):
    is_dark: bool = True
    keyboard_layout: str = "UA"
    accent_color: str = "#58A6FF"


class HardwareState(BaseModel):
    volume: int = Field(default=50, ge=0, le=100)
    is_muted: bool = False
    brightness: int = Field(default=80, ge=5, le=100)
    wifi_enabled: bool = True


class AIState(BaseModel):
    selected_model: str = "gemma4:e4b"
    provider: str = "ollama"
    voice_output: bool = False
    fast_path_threshold: float = Field(default=0.92, ge=0.5, le=1.0)


class ShellSnapshotSchema(BaseModel):
    ui: AppearanceState = Field(default_factory=AppearanceState)
    hardware: HardwareState = Field(default_factory=HardwareState)
    ai: AIState = Field(default_factory=AIState)


class ThemeSnapshotSchema(BaseModel):
    is_dark: bool = True