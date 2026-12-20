from pathlib import Path
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from dumb_ui.facades_for_qml.communication_with_system_facade import CommunicationWithSystemFacade
from dumb_ui.facades_for_qml.core_facade import CoreFacade
from dumb_ui.facades_for_qml.snapshot_facade import SnapshotFacade
from dumb_ui.facades_for_qml.chat_facade import ChatFacade

def main():
    app = QGuiApplication(sys.argv)
    engine = QQmlApplicationEngine()
    set_facaces(engine, app)
    qml_root = Path(__file__).parent / "frontend"
    engine.addImportPath(str(qml_root))
    qml_file = Path(__file__).resolve().parent / "frontend" / "main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_file)))
    if not engine.rootObjects():
        sys.exit(-1)
    sys.exit(app.exec())


def set_facaces(engine: QQmlApplicationEngine, app: QGuiApplication) -> None:
    sys_facade = CommunicationWithSystemFacade(parent=app)
    snapshot_facade = SnapshotFacade(parent=app)
    chat_facade = ChatFacade(parent=app)
    core_facade = CoreFacade(parent=app)
    engine.rootContext().setContextProperty("sysFacade", sys_facade)
    engine.rootContext().setContextProperty("snapshotFacade", snapshot_facade)
    engine.rootContext().setContextProperty("chatFacade", chat_facade)
    engine.rootContext().setContextProperty("coreFacade", core_facade)


if __name__ == "__main__":
    main()
