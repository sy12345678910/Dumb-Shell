from abc import ABC, abstractmethod
from typing import Any

from shared.settings_schemas import ACCENT_PRESETS, SettingsSchema


class SettingsCommand[T](ABC):
    """Base command for settings operations."""

    @abstractmethod
    def execute(self) -> T:
        raise NotImplementedError


class GetSchemaFieldsCommand(SettingsCommand[list[dict[str, Any]]]):
    """Extracts and sorts UI field descriptors for a category from Pydantic JSON schema."""

    def __init__(
        self,
        category: str,
        schema_cls: type[SettingsSchema] = SettingsSchema,
    ) -> None:
        self._category = category
        self._schema_cls = schema_cls

    def execute(self) -> list[dict[str, Any]]:
        schema = self._schema_cls.model_json_schema()
        properties: dict[str, dict[str, Any]] = schema.get("properties", {})
        fields: list[dict[str, Any]] = []
        for key, prop in properties.items():
            if prop.get("hidden") or prop.get("category") != self._category:
                continue
            entry = dict(prop)
            entry["key"] = key
            fields.append(entry)
        fields.sort(key=lambda item: int(item.get("order", 0)))
        return fields


class SetSettingValueCommand(SettingsCommand[SettingsSchema]):
    """Validates and applies a single setting update, supporting undo."""

    def __init__(self, current: SettingsSchema, key: str, value: Any) -> None:
        self._previous = current
        self._key = key
        self._value = value
        self.changed = False

    def execute(self) -> SettingsSchema:
        if self._key not in SettingsSchema.model_fields:
            return self._previous

        if getattr(self._previous, self._key) == self._value:
            return self._previous

        data = self._previous.model_dump()
        data[self._key] = self._value
        if self._key == "accent_preset" and self._value in ACCENT_PRESETS:
            palette = ACCENT_PRESETS[self._value]
            data["accent_color"] = palette[1] if data.get("is_dark", True) else palette[0]
        elif self._key == "is_dark":
            preset = data.get("accent_preset", "blue")
            if preset in ACCENT_PRESETS:
                palette = ACCENT_PRESETS[preset]
                data["accent_color"] = palette[1] if bool(self._value) else palette[0]

        self.changed = True
        return SettingsSchema.model_validate(data)

    def undo(self) -> SettingsSchema:
        return self._previous
