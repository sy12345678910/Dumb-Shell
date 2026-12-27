"""Async D-Bus client for the dumb-system daemon (org.dumbshell.System)."""

from typing import Any

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus

from shared.dbus_service_names import (
    DBUS_SYSTEM_INTERFACE_NAME,
    DBUS_SYSTEM_OBJECT_PATH,
    DBUS_SYSTEM_SERVICE_NAME,
)
from shared.system_schemas import AudioStateSchema, WifiStatusSchema


class DumbSystemClient:
    """Typed async client mirroring the SystemInterface D-Bus API."""

    def __init__(
        self,
        service_name: str = DBUS_SYSTEM_SERVICE_NAME,
        object_path: str = DBUS_SYSTEM_OBJECT_PATH,
        interface_name: str = DBUS_SYSTEM_INTERFACE_NAME,
    ) -> None:
        self._service = service_name
        self._path = object_path
        self._interface = interface_name
        self._bus: MessageBus | None = None

    async def connect(self) -> None:
        if self._bus is None:
            self._bus = await MessageBus().connect()

    async def close(self) -> None:
        if self._bus is not None:
            self._bus.disconnect()
            self._bus = None

    async def _call(self, member: str, signature: str, body: list[Any]) -> Any:
        await self.connect()
        assert self._bus is not None
        reply = await self._bus.call(
            Message(
                destination=self._service,
                path=self._path,
                interface=self._interface,
                member=member,
                signature=signature,
                body=body,
            )
        )
        if reply is None:
            return None
        if reply.message_type == MessageType.ERROR:
            err = reply.body[0] if reply.body else reply.error_name
            raise RuntimeError(f"D-Bus error calling {member}: {err}")
        return reply.body[0] if reply.body else None

    async def ping(self) -> bool:
        return await self._call("Ping", "", []) == "pong"

    async def get_audio_state(self) -> AudioStateSchema:
        raw = await self._call("GetAudioState", "", [])
        return AudioStateSchema.model_validate_json(raw)

    async def set_volume(self, volume: int) -> bool:
        return bool(await self._call("SetVolume", "i", [int(volume)]))

    async def toggle_mute(self) -> bool:
        return bool(await self._call("ToggleMute", "", []))

    async def get_brightness(self) -> int:
        return int(await self._call("GetBrightness", "", []))

    async def set_brightness(self, value: int) -> bool:
        return bool(await self._call("SetBrightness", "i", [int(value)]))

    async def get_wifi_status(self) -> WifiStatusSchema:
        raw = await self._call("GetWifiStatus", "", [])
        return WifiStatusSchema.model_validate_json(raw)

    async def connect_wifi(self, ssid: str, password: str = "") -> bool:
        return bool(
            await self._call("ConnectWifi", "ss", [ssid, password])
        )

    async def disconnect_wifi(self, ssid: str) -> bool:
        return bool(await self._call("DisconnectWifi", "s", [ssid]))

    async def set_wifi_radio(self, enabled: bool) -> bool:
        return bool(await self._call("SetWifiRadio", "b", [enabled]))

    async def refresh_wifi(self) -> bool:
        return bool(await self._call("RefreshWifi", "", []))

    async def power_action(self, action_name: str) -> bool:
        return bool(await self._call("PowerAction", "s", [action_name]))

    async def start_terminal(self, cwd: str) -> bool:
        return bool(await self._call("StartTerminal", "s", [cwd]))

    async def __aenter__(self) -> "DumbSystemClient":
        await self.connect()
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.close()
