import asyncio
import json
import logging
from typing import Annotated

from dbus_fast import NameFlag, RequestNameReply
from dbus_fast.aio import MessageBus
from dbus_fast.annotations import DBusSignature
from dbus_fast.service import ServiceInterface, method, signal

from dumb_system.hardware.manager import SystemManager
from shared.dbus_service_names import (
    DBUS_SYSTEM_INTERFACE_NAME,
    DBUS_SYSTEM_OBJECT_PATH,
    DBUS_SYSTEM_SERVICE_NAME,
)
from shared.system_schemas import AudioStateSchema, WifiStatusSchema
from shared.wm_schemas import WmEventSchema

logger = logging.getLogger(__name__)

DBusStr = Annotated[str, DBusSignature("s")]
DBusBool = Annotated[bool, DBusSignature("b")]
DBusInt = Annotated[int, DBusSignature("i")]


class SystemInterface(ServiceInterface):
    """D-Bus facade exposing hardware state and actions over JSON/typed values."""

    def __init__(self, manager: SystemManager | None = None) -> None:
        super().__init__(DBUS_SYSTEM_INTERFACE_NAME)
        self._manager = manager or SystemManager()
        self._manager.on_audio_change = self._emit_audio_changed
        self._manager.on_brightness_change = self._emit_brightness_changed
        self._manager.on_wifi_change = self._emit_wifi_changed
        self._manager.on_wm_event = self._emit_wm_changed

    async def start(self) -> None:
        await self._manager.start()

    async def aclose(self) -> None:
        await self._manager.aclose()

    @method()
    def Ping(self) -> DBusStr:
        return "pong"

    @method()
    def GetAudioState(self) -> DBusStr:
        return self._manager.audio.state.model_dump_json()

    @method()
    async def SetVolume(self, volume: DBusInt) -> DBusBool:
        return await self._manager.audio.set_volume(volume)

    @method()
    async def ToggleMute(self) -> DBusBool:
        return await self._manager.audio.toggle_mute()

    @method()
    async def GetBrightness(self) -> DBusInt:
        return await self._manager.brightness.get()

    @method()
    async def SetBrightness(self, value: DBusInt) -> DBusBool:
        return await self._manager.brightness.set(value)

    @method()
    def GetWifiStatus(self) -> DBusStr:
        return self._manager.wifi.status.model_dump_json()

    @method()
    async def ConnectWifi(self, ssid: DBusStr, password: DBusStr = "") -> DBusBool:
        return await self._manager.wifi.connect(ssid, password)

    @method()
    async def DisconnectWifi(self, ssid: DBusStr) -> DBusBool:
        return await self._manager.wifi.disconnect(ssid)

    @method()
    async def SetWifiRadio(self, enabled: DBusBool) -> DBusBool:
        return await self._manager.wifi.set_radio(enabled)

    @method()
    async def RefreshWifi(self) -> DBusBool:
        await self._manager.wifi.refresh(rescan=True)
        return True

    @method()
    async def PowerAction(self, action_name: DBusStr) -> DBusBool:
        return await self._manager.power.execute(action_name)

    @method()
    async def StartTerminal(self, cwd: DBusStr) -> DBusBool:
        return await self._manager.start_terminal(cwd)

    @method()
    async def GetApps(self) -> DBusStr:
        snapshot = await self._manager.apps.get_snapshot()
        return snapshot.model_dump_json()

    @method()
    async def LaunchApp(self, desktop_id: DBusStr) -> DBusBool:
        return await self._manager.apps.launch(desktop_id)

    @method()
    async def GetWorkspaces(self) -> DBusStr:
        workspaces = await self._manager.wm.get_workspaces()
        return json.dumps([w.model_dump() for w in workspaces])

    @method()
    async def GetWindows(self) -> DBusStr:
        windows = await self._manager.wm.get_windows()
        return json.dumps([w.model_dump() for w in windows])

    @method()
    async def GetActiveWindow(self) -> DBusStr:
        window = await self._manager.wm.get_active_window()
        return window.model_dump_json() if window is not None else ""

    @method()
    async def GetWindowIcon(self, window_id: DBusStr) -> DBusStr:
        icon = await self._manager.wm.get_window_icon(window_id)
        return icon or ""

    @method()
    async def SwitchWorkspace(self, workspace_id: DBusInt) -> DBusBool:
        return await self._manager.wm.switch_workspace(workspace_id)

    @method()
    async def FocusWindow(self, window_id: DBusStr) -> DBusBool:
        return await self._manager.wm.focus_window(window_id)

    @method()
    async def MoveWindowToWorkspace(self, window_id: DBusStr, workspace_id: DBusInt) -> DBusBool:
        return await self._manager.wm.move_window_to_workspace(window_id, workspace_id)

    @method()
    async def ToggleFullscreen(self, window_id: DBusStr = "") -> DBusBool:
        return await self._manager.wm.toggle_fullscreen(window_id or None)

    @method()
    async def CloseWindow(self, window_id: DBusStr) -> DBusBool:
        return await self._manager.wm.close_window(window_id)

    @method()
    async def CaptureSnapshot(self, path: DBusStr, entry_id: DBusStr) -> DBusBool:
        return await asyncio.to_thread(self._manager.undo.capture_file, path, entry_id)

    @method()
    async def RestoreSnapshot(self, entry_id: DBusStr) -> DBusBool:
        return await asyncio.to_thread(self._manager.undo.restore_file, entry_id)

    @method()
    async def DeleteSnapshotBlob(self, entry_id: DBusStr) -> DBusBool:
        try:
            await asyncio.to_thread(self._manager.undo.delete_blob, entry_id)
        except ValueError:
            return False
        return True

    @signal()
    def AudioChanged(self, payload_json: DBusStr) -> DBusStr:
        return payload_json

    @signal()
    def BrightnessChanged(self, value: DBusInt) -> DBusInt:
        return value

    @signal()
    def WifiChanged(self, payload_json: DBusStr) -> DBusStr:
        return payload_json

    @signal()
    def WmChanged(self, payload_json: DBusStr) -> DBusStr:
        return payload_json

    def _emit_wm_changed(self, event: WmEventSchema) -> None:
        self.WmChanged(event.model_dump_json())

    def _emit_audio_changed(self, state: AudioStateSchema) -> None:
        self.AudioChanged(state.model_dump_json())

    def _emit_brightness_changed(self, value: int) -> None:
        self.BrightnessChanged(value)

    def _emit_wifi_changed(self, status: WifiStatusSchema) -> None:
        self.WifiChanged(status.model_dump_json())


class SystemServer:
    """Async D-Bus server hosting SystemInterface on the session bus."""

    def __init__(
        self,
        manager: SystemManager | None = None,
        service_name: str = DBUS_SYSTEM_SERVICE_NAME,
        object_path: str = DBUS_SYSTEM_OBJECT_PATH,
        interface: SystemInterface | None = None,
    ) -> None:
        self.service_name = service_name
        self.object_path = object_path
        if interface is not None:
            self.interface = interface
        else:
            self.interface = SystemInterface(manager=manager)
        self._bus: MessageBus | None = None
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        if self._bus is not None:
            return
        self._stop_event.clear()
        self._bus = await MessageBus().connect()
        self._bus.export(self.object_path, self.interface)
        # DO_NOT_QUEUE makes a taken name fail immediately instead of waiting in line.
        reply = await self._bus.request_name(self.service_name, NameFlag.DO_NOT_QUEUE)
        if reply is not RequestNameReply.PRIMARY_OWNER:
            logger.error(
                "D-Bus name %s is already owned by another process (reply: %s); exiting",
                self.service_name,
                reply.name,
            )
            self._bus.disconnect()
            self._bus = None
            raise SystemExit(1)
        await self.interface.start()

    async def stop(self) -> None:
        self._stop_event.set()
        await self.interface.aclose()
        if self._bus is not None:
            self._bus.disconnect()
            self._bus = None

    async def run_forever(self) -> None:
        await self.start()
        try:
            await self._stop_event.wait()
        finally:
            await self.stop()

    async def __aenter__(self) -> "SystemServer":
        await self.start()
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.stop()
