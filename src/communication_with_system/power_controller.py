import getpass
import subprocess
from PySide6.QtCore import QObject


class PowerController(QObject):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._actions: dict[str, list[str]] = {
            "shutdown": ["systemctl", "poweroff"],
            "reboot": ["systemctl", "reboot"],
            "suspend": ["systemctl", "suspend"],
            "hibernate": ["systemctl", "hibernate"],
            "logout": ["loginctl", "terminate-user", getpass.getuser()],
        }

    def execute(self, action_name: str) -> bool:
        cmd = self._actions.get(action_name)
        if not cmd:
            return False

        try:
            subprocess.Popen(cmd, start_new_session=True)
            return True
        except OSError:
            return False
