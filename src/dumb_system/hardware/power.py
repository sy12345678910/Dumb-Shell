import getpass
import logging

from dumb_system.hardware import _proc

logger = logging.getLogger(__name__)

_ACTIONS: dict[str, list[str]] = {
    "shutdown": ["systemctl", "poweroff"],
    "reboot": ["systemctl", "reboot", "-i"],
    "suspend": ["systemctl", "suspend", "-i"],
    "hibernate": ["systemctl", "hibernate", "-i"],
    "logout": ["loginctl", "terminate-user", "-i", getpass.getuser()],
}


class PowerController:
    async def execute(self, action_name: str) -> bool:
        cmd = _ACTIONS.get(action_name)
        if not cmd:
            return False
        try:
            await _proc.spawn_detached(*cmd)
            return True
        except OSError:
            logger.exception("Failed to execute power action %r", action_name)
            return False
