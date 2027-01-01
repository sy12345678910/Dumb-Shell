"""Executes Wi-Fi connect, disconnect, and radio toggle commands via `nmcli`."""

import asyncio
import logging
import re

from dumb_system.hardware import _proc
from dumb_system.hardware.wifi.methods import (
    find_profile_uuid,
    get_saved_ssids,
    is_psk_profile,
)

logger = logging.getLogger(__name__)

_HEX_PSK = re.compile(r"[0-9a-fA-F]{64}")
# Seconds nmcli waits for an activation. The UI stops waiting for a reply after 25 s.
_UP_WAIT = "10"
# Only catches an nmcli that hangs, so it must stay above _UP_WAIT.
_NMCLI_TIMEOUT = 15.0


def _is_usable_psk(password: str) -> bool:
    """Whether `password` is a WPA key that `nmcli connection edit` takes unchanged.

    The editor reads one command per line and strips the value, and it exits with 0
    even when it cannot save the value, so this has to be checked up front.
    """
    if password != password.strip() or not password.isprintable():
        return False
    return 8 <= len(password.encode()) <= 63 or _HEX_PSK.fullmatch(password) is not None


class WifiActions:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    async def connect(self, ssid: str, password: str = "") -> bool:
        async with self._lock:
            if password:
                return await self._connect_with_password(ssid, password)
            if ssid in await get_saved_ssids():
                return await self._up(ssid)
            return await self._run("dev", "wifi", "connect", ssid)

    async def disconnect(self, ssid: str) -> bool:
        async with self._lock:
            return await self._run("con", "down", ssid)

    async def set_radio(self, enabled: bool) -> bool:
        async with self._lock:
            return await self._run("radio", "wifi", "on" if enabled else "off")

    async def _connect_with_password(self, ssid: str, password: str) -> bool:
        if not _is_usable_psk(password):
            logger.error("Unusable Wi-Fi password for %s: wrong length or characters", ssid)
            return False
        uuid, created = await self._ensure_profile(ssid)
        if uuid is None:
            logger.error("No Wi-Fi profile for %s", ssid)
            return False
        if not created and not await is_psk_profile(uuid):
            logger.error("Profile %s is not WPA-PSK; leaving it unchanged", ssid)
            return False

        # The editor reads stdin without a TTY, which keeps the secret out of the
        # argument list visible to `ps`.
        # An agent-owned secret (psk-flags 1) is not saved in the profile, so reset the flags
        # with `remove`: the editor adds to flag values, which makes `set psk-flags 0` a no-op.
        script = (
            "set wifi-sec.key-mgmt wpa-psk\n"
            "remove wifi-sec.psk-flags\n"
            f"set wifi-sec.psk {password}\n"
            "save\nquit\n"
        )
        ok = await self._run("con", "edit", "uuid", uuid, input_text=script) and (
            await self._up("uuid", uuid)
        )
        if created:
            if ok:
                await self._run("con", "modify", "uuid", uuid, "connection.autoconnect", "yes")
            else:
                await self._run("con", "delete", "uuid", uuid)
        return ok

    async def _ensure_profile(self, ssid: str) -> tuple[str | None, bool]:
        """UUID of the profile for `ssid`, created if missing, and whether it is new."""
        try:
            if uuid := await find_profile_uuid(ssid):
                return uuid, False
            # Autoconnect stays off until the password is known to work.
            if not await self._run(
                *("con", "add", "type", "wifi", "con-name", ssid),
                *("ifname", "*", "ssid", ssid, "connection.autoconnect", "no"),
            ):
                return None, False
            return await find_profile_uuid(ssid), True
        except (OSError, TimeoutError):
            logger.exception("Failed to look up the Wi-Fi profile for %s", ssid)
            return None, False

    async def _up(self, *target: str) -> bool:
        return await self._run("--wait", _UP_WAIT, "con", "up", *target)

    async def _run(self, *args: str, input_text: str | None = None) -> bool:
        stdin = input_text.encode() if input_text is not None else None
        try:
            # Never log stdout: `con edit` echoes its input there, password included.
            code, _out, err = await _proc.run(
                "nmcli", *args, timeout=_NMCLI_TIMEOUT, input_data=stdin
            )
        except (OSError, TimeoutError):
            logger.exception("nmcli %s failed", " ".join(args))
            return False
        if code != 0:
            logger.error("nmcli %s exited with %s: %s", " ".join(args), code, err.strip())
            return False
        return True
