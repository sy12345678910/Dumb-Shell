"""Async `nmcli` queries: radio state and saved (known) Wi-Fi networks."""

import logging

from dumb_system.hardware import _proc
from dumb_system.hardware.wifi.nmcli import parse_saved_ssids

logger = logging.getLogger(__name__)


async def query_radio_enabled() -> bool:
    try:
        _code, out, _err = await _proc.run("nmcli", "radio", "wifi", timeout=2.0)
        return out.strip() == "enabled"
    except (OSError, TimeoutError):
        logger.exception("Failed to query nmcli radio state")
        return False


async def get_saved_ssids() -> set[str]:
    try:
        _code, out, _err = await _proc.run(
            "nmcli", "-t", "-f", "NAME,TYPE", "con", "show", timeout=2.0
        )
        return parse_saved_ssids(out)
    except (OSError, TimeoutError):
        logger.exception("Failed to query saved nmcli connections")
        return set()
