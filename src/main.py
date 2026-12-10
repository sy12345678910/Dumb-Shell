from pathlib import Path
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from backend.facades_for_qml.communication_with_system_facade import CommunicationWithSystemFacade

def main():
    app = QGuiApplication(sys.argv)
    engine = QQmlApplicationEngine()
    set_facaces(engine, app)
    qml_file = Path(__file__).resolve().parent / "frontend" / "main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_file)))
    if not engine.rootObjects():
        sys.exit(-1)
    sys.exit(app.exec())

def set_facaces(engine: QQmlApplicationEngine, app: QGuiApplication) -> None:
    sys_facade = CommunicationWithSystemFacade(parent=app)
    engine.rootContext().setContextProperty("sysFacade", sys_facade)


if __name__ == "__main__":
    main()
