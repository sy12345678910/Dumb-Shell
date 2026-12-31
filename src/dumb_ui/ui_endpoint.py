import os
import sys
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QLibraryInfo,
    QLocale,
    QObject,
    QTranslator,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from dumb_ui.facades_for_qml.chat_facade import ChatFacade
from dumb_ui.facades_for_qml.core_facade import CoreFacade
from dumb_ui.facades_for_qml.settings_facade import SettingsFacade
from dumb_ui.facades_for_qml.system_facade import SystemFacade
from dumb_ui.facades_for_qml.topbar_facade import TopBarFacade
from dumb_ui.facades_for_qml.undo_facade import UndoFacade

I18N_DIR = Path(__file__).parent / "frontend" / "i18n"


def _layer_shell_available() -> bool:
    """Return True if the Qt Wayland `layer-shell` integration plugin exists."""
    plugin_roots = [
        Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)),
        Path("/usr/lib/qt6/plugins"),
        Path("/usr/lib64/qt6/plugins"),
    ]
    return any(
        any((root / "wayland-shell-integration").glob("*layer-shell*.so"))
        for root in plugin_roots
        if (root / "wayland-shell-integration").is_dir()
    )


def _configure_shell_env() -> bool:
    """Enable `wlr-layer-shell` in shell mode when the plugin is available."""
    shell_mode = os.environ.get("DUMB_SHELL_MODE") == "1"
    if shell_mode and os.environ.get("XDG_SESSION_TYPE") == "wayland" and _layer_shell_available():
        os.environ.setdefault("QT_WAYLAND_SHELL_INTEGRATION", "layer-shell")
        return True
    return shell_mode


class Localization(QObject):
    """Installs QTranslator for QML qsTr() strings and allows runtime switching."""

    localeChanged = Signal()

    def __init__(
        self,
        app: QGuiApplication,
        engine: QQmlApplicationEngine,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._app = app
        self._engine = engine
        self._translator: QTranslator | None = None
        self._locale = QLocale.system().name()
        self._install(self._locale)

    @Property(str, notify=localeChanged)
    def locale(self) -> str:
        return self._locale

    @Slot(str)
    def setLocale(self, name: str) -> None:
        if not name or name == self._locale:
            return
        self._locale = name
        self._install(name)
        self.localeChanged.emit()
        self._engine.retranslate()

    def _install(self, name: str) -> None:
        if self._translator is not None:
            self._app.removeTranslator(self._translator)
            self._translator.deleteLater()
            self._translator = None

        # English is the source language, so no translation needed
        short_name = name.split("_", maxsplit=1)[0]
        if short_name == "en":
            return

        translator = QTranslator(self._app)
        candidates = [name, short_name]
        for candidate in candidates:
            if translator.load(str(I18N_DIR / candidate)):
                self._app.installTranslator(translator)
                self._translator = translator
                return
        translator.deleteLater()


def main() -> None:
    shell_mode = _configure_shell_env()
    app = QGuiApplication(sys.argv)
    engine = QQmlApplicationEngine()
    localization = Localization(app, engine, parent=app)
    set_facades(engine, app, localization)
    engine.rootContext().setContextProperty("localization", localization)
    engine.rootContext().setContextProperty("shellMode", shell_mode)
    qml_root = Path(__file__).parent / "frontend"
    engine.addImportPath(str(qml_root))
    engine.addImportPath(str(qml_root / "components"))
    qml_file = Path(__file__).resolve().parent / "frontend" / "main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_file)))
    if not engine.rootObjects():
        sys.exit(-1)
    sys.exit(app.exec())


def set_facades(
    engine: QQmlApplicationEngine, app: QGuiApplication, localization: Localization
) -> None:
    sys_facade = SystemFacade(parent=app)
    chat_facade = ChatFacade(parent=app)
    core_facade = CoreFacade(parent=app)
    settings_facade = SettingsFacade(
        parent=app, core_facade_getter=lambda: core_facade, localization=localization
    )
    topbar_facade = TopBarFacade(parent=app)
    undo_facade = UndoFacade(parent=app)
    engine.rootContext().setContextProperty("sysFacade", sys_facade)
    engine.rootContext().setContextProperty("chatFacade", chat_facade)
    engine.rootContext().setContextProperty("coreFacade", core_facade)
    engine.rootContext().setContextProperty("settingsFacade", settings_facade)
    engine.rootContext().setContextProperty("topBarFacade", topbar_facade)
    engine.rootContext().setContextProperty("undoFacade", undo_facade)


if __name__ == "__main__":
    main()
