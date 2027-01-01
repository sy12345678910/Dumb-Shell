import logging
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
from PySide6.QtQml import QQmlApplicationEngine, QQmlError

from dumb_ui.facades_for_qml.chat_facade import ChatFacade
from dumb_ui.facades_for_qml.core_facade import CoreFacade
from dumb_ui.facades_for_qml.screens_facade import ScreensFacade
from dumb_ui.facades_for_qml.settings_facade import SettingsFacade
from dumb_ui.facades_for_qml.system_facade import SystemFacade
from dumb_ui.facades_for_qml.topbar_facade import TopBarFacade
from dumb_ui.facades_for_qml.undo_facade import UndoFacade
from dumb_ui.offline_network import OfflineNetworkFactory

I18N_DIR = Path(__file__).parent / "frontend" / "i18n"
logger = logging.getLogger(__name__)


def _layer_shell_available() -> bool:
    """Return True if Qt Wayland `layer-shell` plugin and QML module exist."""
    plugin_roots = [
        Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)),
        Path("/usr/lib/qt6/plugins"),
        Path("/usr/lib64/qt6/plugins"),
    ]
    qml_roots = [
        Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.QmlImportsPath)),
        Path("/usr/lib/qt6/qml"),
        Path("/usr/lib64/qt6/qml"),
    ]
    has_plugin = any(
        any((root / "wayland-shell-integration").glob("*layer-shell*.so"))
        for root in plugin_roots
        if (root / "wayland-shell-integration").is_dir()
    )
    has_qml = any((root / "org" / "kde" / "layershell" / "qmldir").is_file() for root in qml_roots)
    return has_plugin and has_qml


def _configure_shell_env() -> tuple[bool, bool]:
    """Return `(shell_mode, use_layer_shell)` and configure Qt shell env."""
    shell_mode = os.environ.get("DUMB_SHELL_MODE") == "1"
    use_layer_shell = (
        shell_mode and os.environ.get("XDG_SESSION_TYPE") == "wayland" and _layer_shell_available()
    )
    if use_layer_shell:
        os.environ.setdefault("QT_WAYLAND_SHELL_INTEGRATION", "layer-shell")
    return shell_mode, use_layer_shell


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


def _load_entry_qml(engine: QQmlApplicationEngine, use_layer_shell: bool) -> bool:
    qml_dir = Path(__file__).resolve().parent / "frontend"
    if use_layer_shell:
        for sys_qml in (Path("/usr/lib/qt6/qml"), Path("/usr/lib64/qt6/qml")):
            if sys_qml.is_dir():
                engine.addImportPath(str(sys_qml))
        load_errors: list[str] = []

        def collect_errors(warnings: list[QQmlError]) -> None:
            load_errors.extend(warning.toString() for warning in warnings)

        engine.warnings.connect(collect_errors)
        engine.load(QUrl.fromLocalFile(str(qml_dir / "ShellMain.qml")))
        engine.warnings.disconnect(collect_errors)
        if engine.rootObjects():
            return True
        logger.error(
            "ShellMain.qml failed to load, falling back to main.qml: %s",
            "; ".join(load_errors),
        )
    engine.load(QUrl.fromLocalFile(str(qml_dir / "main.qml")))
    return bool(engine.rootObjects())


def main() -> None:
    shell_mode, use_layer_shell = _configure_shell_env()
    app = QGuiApplication(sys.argv)
    engine = QQmlApplicationEngine()
    # The engine does not own the factory, so it has to stay referenced here.
    network_factory = OfflineNetworkFactory()
    engine.setNetworkAccessManagerFactory(network_factory)
    localization = Localization(app, engine, parent=app)
    set_facades(engine, app, localization)
    engine.rootContext().setContextProperty("localization", localization)
    engine.rootContext().setContextProperty("shellMode", shell_mode)
    qml_root = Path(__file__).parent / "frontend"
    engine.addImportPath(str(qml_root))
    engine.addImportPath(str(qml_root / "components"))
    if not _load_entry_qml(engine, use_layer_shell):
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
    screens_facade = ScreensFacade(app, parent=app)
    engine.rootContext().setContextProperty("sysFacade", sys_facade)
    engine.rootContext().setContextProperty("chatFacade", chat_facade)
    engine.rootContext().setContextProperty("coreFacade", core_facade)
    engine.rootContext().setContextProperty("settingsFacade", settings_facade)
    engine.rootContext().setContextProperty("topBarFacade", topbar_facade)
    engine.rootContext().setContextProperty("undoFacade", undo_facade)
    engine.rootContext().setContextProperty("screensFacade", screens_facade)


if __name__ == "__main__":
    main()
