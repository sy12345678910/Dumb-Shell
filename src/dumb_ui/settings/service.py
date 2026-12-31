import json
from typing import Any

from PySide6.QtCore import QObject, Signal

from dumb_ui.async_runner import AsyncOperationRunner
from dumb_ui.settings.commands import GetSchemaFieldsCommand, SetSettingValueCommand
from shared.settings_schemas import ACCENT_PRESETS, SettingsMemento, SettingsSchema


class SettingsService(QObject):
    """Manages settings state, Memento persistence, and command execution."""

    settingsChanged = Signal()
    settingsSaved = Signal()
    dirtyChanged = Signal()
    fontScaleChanged = Signal()
    fontFamilyChanged = Signal()
    accentPresetChanged = Signal(str)
    isDarkChanged = Signal()
    languageChanged = Signal(str)
    dbusTimeoutChanged = Signal(int)

    def __init__(
        self,
        parent: QObject | None = None,
        runner: AsyncOperationRunner | None = None,
    ) -> None:
        super().__init__(parent)
        self._runner = runner or AsyncOperationRunner(self)
        self._settings = SettingsSchema()
        self._memento: SettingsMemento | None = None
        self._dirty = False

        self._load_settings()

    @property
    def settings(self) -> SettingsSchema:
        return self._settings

    @property
    def is_dirty(self) -> bool:
        return self._dirty

    @property
    def accent_presets(self) -> dict[str, list[str]]:
        return {k: list(v) for k, v in ACCENT_PRESETS.items()}

    @property
    def ui_schema_json(self) -> str:
        return json.dumps(SettingsSchema.model_json_schema(), ensure_ascii=False)

    def get_schema_fields(self, category: str) -> list[dict[str, Any]]:
        return GetSchemaFieldsCommand(category).execute()

    def get_value(self, key: str) -> Any:
        if key not in SettingsSchema.model_fields:
            return None
        return getattr(self._settings, key)

    def set_value(self, key: str, value: Any) -> None:
        command = SetSettingValueCommand(self._settings, key, value)
        updated = command.execute()
        if not command.changed:
            return

        self._ensure_memento()
        self._settings = updated
        self._emit_field_signal(key)
        self.settingsChanged.emit()
        self._set_dirty()

    def create_memento_json(self) -> str:
        return SettingsMemento.from_settings(self._settings).to_json()

    def restore_memento_json(self, raw_json: str) -> None:
        memento = SettingsMemento.from_json(raw_json)
        self._ensure_memento()
        self._settings = memento.restore()
        self._emit_all_changed()
        self._set_dirty()

    def save(self) -> None:
        def on_success(saved: bool) -> None:
            if saved:
                self._memento = None
                self._dirty = False
                self.dirtyChanged.emit()
                self.settingsSaved.emit()

        self._runner.submit(lambda client: client.save_settings(self._settings), on_success)

    def cancel(self) -> None:
        if self._memento is None:
            return
        self._settings = self._memento.restore()
        self._memento = None
        self._dirty = False
        self._emit_all_changed()
        self.dirtyChanged.emit()

    def reset_to_defaults(self) -> None:
        self._ensure_memento()
        self._settings = SettingsSchema()
        self._emit_all_changed()
        self._set_dirty()

    def _ensure_memento(self) -> None:
        if self._memento is None:
            self._memento = SettingsMemento.from_settings(self._settings)

    def _set_dirty(self) -> None:
        if not self._dirty:
            self._dirty = True
            self.dirtyChanged.emit()

    def _emit_field_signal(self, key: str) -> None:
        if key == "is_dark":
            self.isDarkChanged.emit()
        elif key == "font_scale":
            self.fontScaleChanged.emit()
        elif key == "font_family":
            self.fontFamilyChanged.emit()
        elif key == "accent_preset":
            self.accentPresetChanged.emit(self._settings.accent_preset)
        elif key == "language":
            self.languageChanged.emit(self._settings.language)
        elif key == "dbus_timeout_seconds":
            self.dbusTimeoutChanged.emit(self._settings.dbus_timeout_seconds)

    def _emit_all_changed(self) -> None:
        self.settingsChanged.emit()
        self.isDarkChanged.emit()
        self.fontScaleChanged.emit()
        self.fontFamilyChanged.emit()
        self.accentPresetChanged.emit(self._settings.accent_preset)
        self.languageChanged.emit(self._settings.language)
        self.dbusTimeoutChanged.emit(self._settings.dbus_timeout_seconds)

    def _load_settings(self) -> None:
        def on_success(settings: SettingsSchema) -> None:
            if self._dirty:
                return
            self._settings = settings
            self._memento = SettingsMemento.from_settings(settings)
            self._dirty = False
            self._emit_all_changed()
            self.dirtyChanged.emit()

        self._runner.submit(lambda client: client.load_settings(), on_success)
