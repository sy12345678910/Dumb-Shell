"""Tests for dumb_system.hardware.wifi.nmcli pure parsing helpers."""

from dumb_system.hardware.wifi.nmcli import (
    parse_profile_uuid,
    parse_saved_ssids,
    parse_scan_output,
    split_nmcli_line,
)


def test_split_nmcli_line_handles_escapes() -> None:
    assert split_nmcli_line("a:b:c") == ["a", "b", "c"]
    assert split_nmcli_line(r"My\:Net:80:WPA2") == ["My:Net", "80", "WPA2"]
    assert split_nmcli_line("") == [""]
    assert split_nmcli_line("trailing\\\\:x") == ["trailing\\", "x"]


def test_parse_scan_output_builds_typed_networks() -> None:
    out = "\n".join(
        [
            "yes:HomeNet:88:WPA2",
            "no:Cafe\\:Net:55:",
            "no:HomeNet:90:WPA2",  # duplicate ssid is dropped
            "no:OpenNet:20:--",
            "garbage-line",
        ]
    )
    result = parse_scan_output(out, saved_ssids={"HomeNet"})

    assert result.active_ssid == "HomeNet"
    assert result.signal_strength == 88
    assert [n.ssid for n in result.networks] == ["HomeNet", "Cafe:Net", "OpenNet"]

    home = result.networks[0]
    assert home.active is True
    assert home.secure is True
    assert home.saved is True
    assert home.signal == 88

    cafe = result.networks[1]
    assert cafe.ssid == "Cafe:Net"
    assert cafe.secure is False
    assert cafe.saved is False


def test_parse_scan_output_keeps_active_access_point_of_a_shared_ssid() -> None:
    out = "\n".join(["no:HomeNet:100:WPA2", "yes:HomeNet:88:WPA2", "no:HomeNet:30:WPA2"])

    result = parse_scan_output(out, saved_ssids=set())

    assert [(n.ssid, n.active, n.signal) for n in result.networks] == [("HomeNet", True, 88)]
    assert result.active_ssid == "HomeNet"
    assert result.signal_strength == 88


def test_parse_scan_output_empty() -> None:
    result = parse_scan_output("", set())
    assert result.networks == []
    assert result.signal_strength == 0
    assert result.active_ssid == ""


def test_parse_saved_ssids_filters_wireless() -> None:
    out = "\n".join(
        [
            r"HomeNet:802-11-wireless",
            "Wired connection 1:802-3-ethernet",
            r"Cafe\:Net:802-11-wireless",
        ]
    )
    assert parse_saved_ssids(out) == {"HomeNet", "Cafe:Net"}


def test_parse_profile_uuid_ignores_other_connection_types() -> None:
    out = "\n".join(
        [
            "HomeNet:uuid-vpn:vpn",
            "HomeNet:uuid-wifi:802-11-wireless",
            r"Cafe\:Net:uuid-cafe:802-11-wireless",
        ]
    )
    assert parse_profile_uuid(out, "HomeNet") == "uuid-wifi"
    assert parse_profile_uuid(out, "Cafe:Net") == "uuid-cafe"
    assert parse_profile_uuid(out, "OtherNet") is None
