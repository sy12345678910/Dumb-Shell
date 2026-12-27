"""Spawn a terminal emulator in the requested working directory."""

import logging
import os
import shutil

from dumb_system.hardware import _proc

logger = logging.getLogger(__name__)

_TERMINALS = [
    "x-terminal-emulator",
    "ptyxis",
    "gnome-terminal",
    "konsole",
    "xfce4-terminal",
    "alacritty",
    "kitty",
    "foot",
    "xterm",
]


async def start_terminal(cwd: str) -> bool:
    terminals = list(_TERMINALS)
    env_term = os.environ.get("TERMINAL")
    if env_term:
        terminals.insert(0, env_term)

    work_dir = cwd if cwd and os.path.isdir(cwd) else os.path.expanduser("~")
    for term in terminals:
        path = shutil.which(term)
        if path:
            try:
                await _proc.spawn_detached(path, cwd=work_dir)
                return True
            except OSError:
                logger.exception("Failed to spawn terminal %r", term)
    logger.error("No supported terminal emulator found")
    return False
