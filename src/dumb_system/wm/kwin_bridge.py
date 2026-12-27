"""D-Bus plumbing for the KWin scripting bridge — no WM logic here.

Owns the session-bus connection, the callback object KWin scripts report
to via `callDBus`, and the loadScript/run/unloadScript lifecycle.
"""

import asyncio
import contextlib
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Annotated, Any

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus
from dbus_fast.annotations import DBusSignature
from dbus_fast.service import ServiceInterface, method

logger = logging.getLogger(__name__)

DBusStr = Annotated[str, DBusSignature("s")]

KWIN_SERVICE = "org.kde.KWin"
VDM_PATH = "/VirtualDesktopManager"
VDM_IFACE = "org.kde.KWin.VirtualDesktopManager"
SCRIPTING_PATH = "/Scripting"
SCRIPTING_IFACE = "org.kde.kwin.Scripting"
SCRIPT_IFACE = "org.kde.kwin.Script"
CALLBACK_IFACE = "org.dumbshell.kwin.Callback"
CALLBACK_PATH = "/KWinCallback"
SCRIPTS_DIR = Path(__file__).parent / "kwin_scripts"
SCRIPT_TIMEOUT = 5.0


class _KwinCallback(ServiceInterface):
    """Receives JSON payloads pushed by KWin scripts via callDBus."""

    def __init__(self) -> None:
        super().__init__(CALLBACK_IFACE)
        self.pending: asyncio.Future[dict[str, Any]] | None = None
        self.events: asyncio.Queue[dict[str, Any]] | None = None

    @method()
    def Report(self, payload: DBusStr) -> None:
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            return
        if data.get("kind") == "event" and self.events is not None:
            self.events.put_nowait(data)
        elif self.pending is not None and not self.pending.done():
            self.pending.set_result(data)


class KwinBridge:
    """Async client for org.kde.KWin: method calls + temp script runner."""

    def __init__(self) -> None:
        self.bus: MessageBus | None = None
        self.callback = _KwinCallback()
        self._script_seq = 0
        self._script_vars: dict[str, str] = {}

    async def ensure_bus(self) -> MessageBus:
        if self.bus is None:
            self.bus = await MessageBus().connect()
            self.bus.export(CALLBACK_PATH, self.callback)
        return self.bus

    async def call(
        self, path: str, interface: str, member: str, signature: str, body: list
    ) -> Any:
        bus = await self.ensure_bus()
        reply = await bus.call(
            Message(
                destination=KWIN_SERVICE,
                path=path,
                interface=interface,
                member=member,
                signature=signature,
                body=body,
            )
        )
        if reply is None or reply.message_type == MessageType.ERROR:
            raise RuntimeError(f"KWin D-Bus call {member} failed")
        return reply.body[0] if reply.body else None

    def script_source(self, name: str) -> str:
        assert self.bus is not None
        template = (SCRIPTS_DIR / name).read_text(encoding="utf-8")
        return template % {
            "dest": self.bus.unique_name,
            "path": CALLBACK_PATH,
            "iface": CALLBACK_IFACE,
            **self._script_vars,
        }

    async def _load_and_run(self, script_js: str, plugin: str) -> int:
        fd, path = tempfile.mkstemp(prefix="dumb-shell-kwin-", suffix=".js")
        os.close(fd)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(script_js)
            script_id = await self.call(
                SCRIPTING_PATH, SCRIPTING_IFACE, "loadScript", "ss", [path, plugin]
            )
            await self.call(
                f"/Scripting/Script{script_id}", SCRIPT_IFACE, "run", "", []
            )
            return int(script_id)
        finally:
            with contextlib.suppress(OSError):
                os.remove(path)

    async def unload(self, plugin: str) -> None:
        with contextlib.suppress(RuntimeError):
            await self.call(SCRIPTING_PATH, SCRIPTING_IFACE, "unloadScript", "s", [plugin])

    async def run_script(self, name: str, **script_vars: str) -> Any:
        """Run a one-shot KWin script; return its `data` payload."""
        await self.ensure_bus()
        self._script_vars = script_vars
        self.callback.pending = asyncio.get_running_loop().create_future()
        plugin = f"dumb_shell_q_{os.getpid()}_{self._script_seq}"
        self._script_seq += 1
        try:
            await self._load_and_run(self.script_source(name), plugin)
            try:
                payload = await asyncio.wait_for(
                    self.callback.pending, timeout=SCRIPT_TIMEOUT
                )
            except TimeoutError:
                logger.debug("KWin script timed out")
                return None
            if payload.get("kind") == "error":
                logger.debug("KWin script error: %s", payload.get("data"))
                return None
            return payload.get("data")
        finally:
            self._script_vars = {}
            self.callback.pending = None
            await self.unload(plugin)

    async def start_events(self, name: str) -> str:
        """Load a persistent event script; return its plugin name."""
        await self.ensure_bus()
        self.callback.events = asyncio.Queue()
        plugin = f"dumb_shell_events_{os.getpid()}"
        fd, path = tempfile.mkstemp(prefix="dumb-shell-kwin-ev-", suffix=".js")
        os.close(fd)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.script_source(name))
            script_id = await self.call(
                SCRIPTING_PATH, SCRIPTING_IFACE, "loadScript", "ss", [path, plugin]
            )
            await self.call(
                f"/Scripting/Script{script_id}", SCRIPT_IFACE, "run", "", []
            )
        except Exception:
            self.callback.events = None
            with contextlib.suppress(OSError):
                os.remove(path)
            raise
        self._events_tmp = path
        return plugin

    async def stop_events(self, plugin: str) -> None:
        self.callback.events = None
        await self.unload(plugin)
        with contextlib.suppress(OSError):
            os.remove(getattr(self, "_events_tmp", ""))
