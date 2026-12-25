import logging
import subprocess

logger = logging.getLogger(__name__)


def split_nmcli_line(line: str) -> list[str]:
    """Split an `nmcli -t` line on unescaped colons."""
    parts: list[str] = []
    current: list[str] = []
    escaped = False
    for ch in line:
        if escaped:
            current.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    parts.append("".join(current))
    return parts


def query_radio_enabled() -> bool:
    try:
        out = subprocess.check_output(["nmcli", "radio", "wifi"], text=True, timeout=2)
        return out.strip() == "enabled"
    except Exception:
        logger.exception("Failed to query nmcli radio state")
        return False


def get_saved_ssids() -> set[str]:
    try:
        out = subprocess.check_output(
            ["nmcli", "-t", "-f", "NAME,TYPE", "con", "show"],
            text=True,
            timeout=2,
        )
        saved: set[str] = set()
        for line in out.strip().splitlines():
            parts = split_nmcli_line(line)
            if len(parts) >= 2 and "wireless" in parts[1]:
                saved.add(parts[0].strip())
        return saved
    except Exception:
        logger.exception("Failed to query saved nmcli connections")
        return set()
