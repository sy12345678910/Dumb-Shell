"""Pure `nmcli -t` parsing helpers — no I/O, fully unit-testable."""

from shared.system_schemas import WifiNetworkSchema, WifiScanResult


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


def parse_scan_output(out: str, saved_ssids: set[str]) -> WifiScanResult:
    """Parse `nmcli -t -f ACTIVE,SSID,SIGNAL,SECURITY dev wifi list` output."""
    networks: dict[str, WifiNetworkSchema] = {}
    signal_strength = 0
    active_ssid = ""

    for line in out.strip().splitlines():
        parts = split_nmcli_line(line)
        if len(parts) < 4:
            continue
        is_active = parts[0] == "yes"
        ssid = parts[1].strip()
        # One row per access point: the one in use wins over others with the same SSID.
        if not ssid or (ssid in networks and not is_active):
            continue

        signal = int(parts[2]) if parts[2].isdigit() else 0
        secure = bool(parts[3].strip())

        if is_active:
            signal_strength = signal
            active_ssid = ssid

        networks[ssid] = WifiNetworkSchema(
            ssid=ssid,
            signal=signal,
            active=is_active,
            secure=secure,
            saved=ssid in saved_ssids,
        )

    return WifiScanResult(
        networks=sorted(networks.values(), key=lambda n: (not n.active, not n.saved, -n.signal)),
        signal_strength=signal_strength,
        active_ssid=active_ssid,
    )


def parse_saved_ssids(out: str) -> set[str]:
    """Parse `nmcli -t -f NAME,TYPE con show` output into wireless SSIDs."""
    saved: set[str] = set()
    for line in out.strip().splitlines():
        parts = split_nmcli_line(line)
        if len(parts) >= 2 and "wireless" in parts[1]:
            saved.add(parts[0].strip())
    return saved


def parse_profile_uuid(out: str, ssid: str) -> str | None:
    """Find the wireless profile named `ssid` in `nmcli -t -f NAME,UUID,TYPE con show`."""
    for line in out.strip().splitlines():
        parts = split_nmcli_line(line)
        if len(parts) >= 3 and "wireless" in parts[2] and parts[0].strip() == ssid:
            return parts[1]
    return None
