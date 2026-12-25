import sys
from pathlib import Path

from PySide6.QtCore import Property, QLocale, QObject, QTranslator, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from dumb_ui.facades_for_qml.chat_facade import ChatFacade
from dumb_ui.facades_for_qml.communication_with_system_facade import CommunicationWithSystemFacade
from dumb_ui.facades_for_qml.core_facade import CoreFacade
from dumb_ui.facades_for_qml.settings_facade import SettingsFacade

I18N_DIR = Path(__file__).parent / "frontend" / "i18n"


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

        translator = QTranslator(self._app)
        short_name = name.split("_", maxsplit=1)[0]
        candidates = [name, short_name]
        if short_name != "uk":
            candidates.append("en")
        for candidate in candidates:
            if translator.load(str(I18N_DIR / candidate)):
                self._app.installTranslator(translator)
                self._translator = translator
                return
        translator.deleteLater()


def main():
    app = QGuiApplication(sys.argv)
    engine = QQmlApplicationEngine()
    set_facades(engine, app)
    localization = Localization(app, engine, parent=app)
    engine.rootContext().setContextProperty("localization", localization)
    qml_root = Path(__file__).parent / "frontend"
    engine.addImportPath(str(qml_root))
    engine.addImportPath(str(qml_root / "components"))
    qml_file = Path(__file__).resolve().parent / "frontend" / "main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_file)))
    if not engine.rootObjects():
        sys.exit(-1)
    sys.exit(app.exec())


def set_facades(engine: QQmlApplicationEngine, app: QGuiApplication) -> None:
    sys_facade = CommunicationWithSystemFacade(parent=app)
    chat_facade = ChatFacade(parent=app)
    core_facade = CoreFacade(parent=app)
    settings_facade = SettingsFacade(parent=app, core_facade_getter=lambda: core_facade)
    engine.rootContext().setContextProperty("sysFacade", sys_facade)
    engine.rootContext().setContextProperty("chatFacade", chat_facade)
    engine.rootContext().setContextProperty("coreFacade", core_facade)
    engine.rootContext().setContextProperty("settingsFacade", settings_facade)


if __name__ == "__main__":
    main()
