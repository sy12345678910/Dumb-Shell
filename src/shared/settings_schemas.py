from pydantic import BaseModel, ConfigDict, Field, field_validator


class SettingsSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_dark: bool = Field(
        default=True,
        title="Темний режим",
        description="Перемикання між світлою та темною палітрою",
        json_schema_extra={"category": "interface", "control": "switch", "order": 1},
    )
    accent_color: str = Field(
        default="#58A6FF",
        json_schema_extra={"hidden": True},
    )
    accent_preset: str = Field(
        default="blue",
        title="Акцентний колір",
        description="Вибір основного кольору інтерфейсу",
        json_schema_extra={"category": "interface", "control": "accent_picker", "order": 2},
    )
    font_scale: float = Field(
        default=1.0,
        ge=0.85,
        le=1.35,
        title="Масштаб шрифтів",
        description="Зміна розміру тексту в інтерфейсі",
        json_schema_extra={
            "category": "interface",
            "control": "slider",
            "step": 0.05,
            "order": 3,
        },
    )
    font_family: str = Field(
        default="System Default",
        title="Шрифт інтерфейсу",
        description="Вибір основного шрифту інтерфейсу",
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
        default="uk",
        title="Мова інтерфейсу",
        json_schema_extra={
            "category": "interface",
            "control": "combo",
            "options": [
                {"label": "Українська", "value": "uk"},
                {"label": "English", "value": "en"},
                {"label": "Deutsch", "value": "de"},
                {"label": "Español", "value": "es"},
            ],
            "order": 5,
        },
    )
    default_model: str = Field(
        default="gemma4:e4b",
        title="Модель за замовчуванням",
        description="Модель, яка використовується для нових чатів",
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
        title="Температура",
        description="Творчість відповідей (0.0 - 2.0)",
        json_schema_extra={"category": "ai", "control": "slider", "step": 0.1, "order": 2},
    )
    history_limit: int = Field(
        default=50,
        ge=10,
        le=200,
        title="Ліміт історії",
        description="Кількість повідомлень, що зберігаються в контексті",
        json_schema_extra={"category": "ai", "control": "spinbox", "order": 3},
    )
    dbus_timeout_seconds: int = Field(
        default=120,
        ge=15,
        le=600,
        title="Таймаут D-Bus",
        description="Час очікування відповіді від dumb-core (секунди)",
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
