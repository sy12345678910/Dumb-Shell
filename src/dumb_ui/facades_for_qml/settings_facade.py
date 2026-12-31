from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from dumb_ui.async_runner import AsyncOperationRunner
from dumb_ui.settings.service import SettingsService

if TYPE_CHECKING:
    from dumb_ui.facades_for_qml.core_facade import CoreFacade


class SettingsFacade(QObject):
    """Thin QML facade delegating settings operations to SettingsService."""

    settingsChanged = Signal()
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
        core_facade_getter: Callable[[], "CoreFacade | None"] | None = None,
        localization: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = SettingsService(self, runner=runner)
        self._get_core_facade = core_facade_getter or (lambda: None)
        self._localization = localization
        self._model_source: tuple[str, str] | None = None
        self._service.settingsChanged.connect(self.settingsChanged)
        self._service.settingsSaved.connect(self._on_settings_saved)
        self._service.dirtyChanged.connect(self.dirtyChanged)
        self._service.fontScaleChanged.connect(self.fontScaleChanged)
        self._service.fontFamilyChanged.connect(self.fontFamilyChanged)
        self._service.accentPresetChanged.connect(self.accentPresetChanged)
        self._service.isDarkChanged.connect(self.isDarkChanged)
        self._service.languageChanged.connect(self._on_language_changed)
        self._service.dbusTimeoutChanged.connect(self._on_dbus_timeout_changed)

    def _on_settings_saved(self) -> None:
        settings = self._service.settings
        model_source = (settings.api_provider, settings.api_key)
        if model_source == self._model_source:
            return
        self._model_source = model_source
        core = self._get_core_facade()
        if core is not None:
            core.refreshModels()

    @Property(bool, notify=isDarkChanged)
    def isDark(self) -> bool:
        return self._service.settings.is_dark

    @Property(str, notify=settingsChanged)
    def accentColor(self) -> str:
        return self._service.settings.accent_color

    @Property(str, notify=accentPresetChanged)
    def accentPreset(self) -> str:
        return self._service.settings.accent_preset

    @Property(float, notify=fontScaleChanged)
    def fontScale(self) -> float:
        return self._service.settings.font_scale

    @Property(str, notify=fontFamilyChanged)
    def fontFamily(self) -> str:
        return self._service.settings.font_family

    @Property(str, notify=languageChanged)
    def language(self) -> str:
        return self._service.settings.language

    @Property(str, notify=settingsChanged)
    def defaultModel(self) -> str:
        return self._service.settings.default_model

    @Property(float, notify=settingsChanged)
    def temperature(self) -> float:
        return self._service.settings.temperature

    @Property(int, notify=settingsChanged)
    def historyLimit(self) -> int:
        return self._service.settings.history_limit

    @Property(int, notify=dbusTimeoutChanged)
    def dbusTimeoutSeconds(self) -> int:
        return self._service.settings.dbus_timeout_seconds

    @Property(bool, notify=dirtyChanged)
    def isDirty(self) -> bool:
        return self._service.is_dirty

    @Property("QVariantMap", constant=True)
    def accentPresets(self) -> dict[str, list[str]]:
        return self._service.accent_presets

    @Property(str, constant=True)
    def uiSchema(self) -> str:
        return self._service.ui_schema_json

    @Slot(str, result="QVariantList")
    def getSchemaFields(self, category: str) -> list[dict[str, Any]]:
        return self._service.get_schema_fields(category)

    @Slot(str, result="QVariant")
    def getValue(self, key: str) -> Any:
        return self._service.get_value(key)

    @Slot(str, "QVariant")
    def setValue(self, key: str, value: Any) -> None:
        self._service.set_value(key, value)

    @Slot(bool)
    def setIsDark(self, is_dark: bool) -> None:
        self._service.set_value("is_dark", bool(is_dark))

    @Slot(str)
    def setAccentColor(self, color: str) -> None:
        self._service.set_value("accent_color", color)

    @Slot(str)
    def setAccentPreset(self, preset: str) -> None:
        self._service.set_value("accent_preset", preset)

    @Slot(float)
    def setFontScale(self, scale: float) -> None:
        self._service.set_value("font_scale", float(scale))

    @Slot(str)
    def setLanguage(self, lang: str) -> None:
        self._service.set_value("language", lang)

    def _on_language_changed(self, lang: str) -> None:
        self.languageChanged.emit(lang)
        if self._localization is not None:
            self._localization.setLocale(lang)

    @Slot(str)
    def setDefaultModel(self, model: str) -> None:
        self._service.set_value("default_model", model)

    @Slot(float)
    def setTemperature(self, temp: float) -> None:
        self._service.set_value("temperature", float(temp))

    @Slot(int)
    def setHistoryLimit(self, limit: int) -> None:
        self._service.set_value("history_limit", int(limit))

    @Slot(int)
    def setDbusTimeoutSeconds(self, timeout_seconds: int) -> None:
        self._service.set_value("dbus_timeout_seconds", int(timeout_seconds))

    @Slot(result=str)
    def createMementoJson(self) -> str:
        return self._service.create_memento_json()

    @Slot(str)
    def restoreMementoJson(self, raw_json: str) -> None:
        self._service.restore_memento_json(raw_json)

    @Slot()
    def save(self) -> None:
        self._service.save()

    @Slot()
    def autoSave(self) -> None:
        self._service.save()

    @Slot()
    def cancel(self) -> None:
        self._service.cancel()

    @Slot()
    def resetToDefaults(self) -> None:
        self._service.reset_to_defaults()

    def _on_dbus_timeout_changed(self, timeout_seconds: int) -> None:
        self.dbusTimeoutChanged.emit(timeout_seconds)
        facade = self._get_core_facade()
        if facade is not None:
            facade.setDbusTimeout(timeout_seconds)
