from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_UNDO_ENTRIES = 200


class SettingsSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_dark: bool = Field(
        default=True,
        title="Dark mode",
        description="Switch between light and dark palette",
        json_schema_extra={"category": "interface", "control": "switch", "order": 1},
    )
    accent_color: str = Field(
        default="#58A6FF",
        json_schema_extra={"hidden": True},
    )
    accent_preset: str = Field(
        default="blue",
        title="Accent color",
        description="Choose primary interface color",
        json_schema_extra={"category": "interface", "control": "accent_picker", "order": 2},
    )
    font_scale: float = Field(
        default=1.0,
        ge=0.85,
        le=1.35,
        title="Font scale",
        description="Adjust interface text size",
        json_schema_extra={
            "category": "interface",
            "control": "slider",
            "step": 0.05,
            "order": 3,
        },
    )
    font_family: str = Field(
        default="System Default",
        title="Interface font",
        description="Choose primary interface font",
        json_schema_extra={
            "category": "interface",
            "control": "combo",
            "options": [
                {"label": "System Default", "value": "System Default"},
                {"label": "Inter", "value": "Inter"},
                {"label": "Noto Sans", "value": "Noto Sans"},
                {"label": "JetBrains Mono", "value": "JetBrains Mono"},
                {"label": "DejaVu Sans", "value": "DejaVu Sans"},
                {"label": "Ubuntu", "value": "Ubuntu"},
            ],
            "order": 4,
        },
    )
    language: str = Field(
        default="en",
        title="Interface language",
        json_schema_extra={
            "category": "interface",
            "control": "combo",
            "options": [
                {"label": "English", "value": "en"},
                {"label": "Українська", "value": "uk"},
                {"label": "Deutsch", "value": "de"},
                {"label": "Español", "value": "es"},
            ],
            "order": 5,
        },
    )
    default_model: str = Field(
        default="gemma4:e4b",
        title="Default model",
        description="Model used for new chats",
        json_schema_extra={
            "category": "ai",
            "control": "model_combo",
            # "order": 1,
        },
    )
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        title="Temperature",
        description="Response creativity (0.0 - 2.0)",
        json_schema_extra={"category": "ai", "control": "slider", "step": 0.1, "order": 2},
    )
    history_limit: int = Field(
        default=50,
        ge=10,
        le=200,
        title="History limit",
        description="Number of messages kept in context",
        json_schema_extra={"category": "ai", "control": "spinbox", "order": 3},
    )
    max_undo_entries: int = Field(
        default=20,
        ge=1,
        le=MAX_UNDO_ENTRIES,
        title="Undo history limit",
        description="Maximum number of agent action snapshots kept for undo",
        json_schema_extra={"category": "ai", "control": "spinbox", "order": 4},
    )
    tool_search_limit: int = Field(
        default=5,
        ge=1,
        le=20,
        title="Tools per search",
        description="How many tools the model receives from one tool search",
        json_schema_extra={"category": "ai", "control": "spinbox", "order": 7},
    )
    api_provider: str = Field(
        default="google-gla",
        title="API provider",
        description="Cloud provider used with the API key",
        json_schema_extra={
            "category": "ai",
            "control": "combo",
            "options": [
                {"label": "Google Gemini", "value": "google-gla"},
                {"label": "OpenAI", "value": "openai"},
                {"label": "Anthropic", "value": "anthropic"},
            ],
            "order": 5,
        },
    )
    api_key: str = Field(
        default="",
        repr=False,
        title="API key",
        description="Secret key to fetch and run models from the selected provider",
        json_schema_extra={"category": "ai", "control": "password", "order": 6},
    )
    dbus_timeout_seconds: int = Field(
        default=120,
        ge=15,
        le=600,
        title="D-Bus timeout",
        description="Time to wait for a response from dumb-core (seconds)",
        json_schema_extra={"category": "system", "control": "spinbox", "order": 1},
    )

    @field_validator("accent_color")
    @classmethod
    def validate_hex_color(cls, v: str) -> str:
        if not v.startswith("#") or len(v) not in (7, 9):
            raise ValueError("accent_color must be a valid hex color (#RRGGBB or #RRGGBBAA)")
        return v

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        valid = {"uk", "en", "de", "es"}
        if v not in valid:
            raise ValueError(f"language must be one of {valid}")
        return v

    @field_validator("api_provider")
    @classmethod
    def validate_api_provider(cls, v: str) -> str:
        valid = {"ollama", "google-gla", "openai", "anthropic"}
        if v not in valid:
            raise ValueError(f"api_provider must be one of {valid}")
        return v


class SettingsMemento:
    """JSON-backed Memento storing an immutable snapshot of SettingsSchema."""

    def __init__(self, state_json: str) -> None:
        self._state_json = SettingsSchema.model_validate_json(state_json).model_dump_json()

    @classmethod
    def from_settings(cls, settings: SettingsSchema) -> "SettingsMemento":
        return cls(settings.model_dump_json())

    @classmethod
    def from_json(cls, raw_json: str) -> "SettingsMemento":
        return cls(raw_json)

    def to_json(self) -> str:
        return self._state_json

    def restore(self) -> SettingsSchema:
        return SettingsSchema.model_validate_json(self._state_json)


# Single source of truth for accent presets, consumed by both the Python
# settings commands and the QML Theme via `settingsFacade.accentPresets`.
# Tuple layout: (light, dark, hover_light, hover_dark).
ACCENT_PRESETS: dict[str, tuple[str, str, str, str]] = {
    "blue": ("#2563EB", "#58A6FF", "#1D4ED8", "#79C0FF"),
    "dark_blue": ("#1F6FEB", "#1F6FEB", "#3B82F6", "#3B82F6"),
    "crimson": ("#DC2626", "#DA3633", "#B91C1C", "#F85149"),
    "orange": ("#D97706", "#D29922", "#B45309", "#E3B341"),
    "emerald": ("#059669", "#238636", "#047857", "#2EA043"),
    "pink": ("#DB2777", "#DB61A2", "#BE185D", "#EE69AC"),
    "purple": ("#7C3AED", "#8957E5", "#6D28D9", "#A371F7"),
    "teal": ("#0D9488", "#14D3A2", "#0F766E", "#5EEAD4"),
}
