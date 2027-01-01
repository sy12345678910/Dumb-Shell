"""Async `nmcli` queries: radio state and saved (known) Wi-Fi networks."""

import logging
import os

from dumb_system.hardware import _proc
from dumb_system.hardware.wifi.nmcli import parse_profile_uuid, parse_saved_ssids

logger = logging.getLogger(__name__)


async def query_nmcli(
    *args: str,
    timeout: float,  # noqa: ASYNC109 - passed through to _proc.run
) -> tuple[int, str, str]:
    """Run an `nmcli` query whose output gets parsed, so it must not be translated.

    Only the message language is overridden: nmcli needs the user's character set
    to decode network names.
    """
    env = dict(os.environ)
    if inherited := env.pop("LC_ALL", ""):  # it would take precedence over LC_MESSAGES
        env["LC_CTYPE"] = inherited
    env["LC_MESSAGES"] = "C"
    return await _proc.run("nmcli", *args, timeout=timeout, env=env)


async def query_radio_enabled() -> bool:
    try:
        _code, out, _err = await query_nmcli("radio", "wifi", timeout=2.0)
        return out.strip() == "enabled"
    except (OSError, TimeoutError):
        logger.exception("Failed to query nmcli radio state")
        return False


async def get_saved_ssids() -> set[str]:
    try:
        _code, out, _err = await query_nmcli("-t", "-f", "NAME,TYPE", "con", "show", timeout=2.0)
        return parse_saved_ssids(out)
    except (OSError, TimeoutError):
        logger.exception("Failed to query saved nmcli connections")
        return set()


async def find_profile_uuid(ssid: str) -> str | None:
    """UUID of the saved Wi-Fi profile named `ssid`, or None if there is none.

    Raises OSError or TimeoutError when the profiles cannot be listed, so that a
    failed query is not taken for a missing profile.
    """
    code, out, err = await query_nmcli("-t", "-f", "NAME,UUID,TYPE", "con", "show", timeout=2.0)
    if code != 0:
        raise OSError(f"nmcli con show exited with {code}: {err.strip()}")
    return parse_profile_uuid(out, ssid)


async def is_psk_profile(uuid: str) -> bool:
    """Whether the profile is WPA-PSK or has no security yet; False if that is unknown.

    Writing a password into an enterprise or SAE profile would turn it into WPA-PSK.
    """
    try:
        code, out, _err = await query_nmcli(
            *("-g", "802-11-wireless-security.key-mgmt", "con", "show", "uuid", uuid),
            timeout=2.0,
        )
    except (OSError, TimeoutError):
        logger.exception("Failed to query the security type of profile %s", uuid)
        return False
    return code == 0 and out.strip() in ("", "wpa-psk")
