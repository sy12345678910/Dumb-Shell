"""Tests for dumb_ui.communication_with_system drivers (no real hardware)."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QObject, Signal

from dumb_ui.communication_with_system import audio as audio_module
from dumb_ui.communication_with_system import brightness as brightness_module
from dumb_ui.communication_with_system import power_controller as power_module
from dumb_ui.communication_with_system import terminal as terminal_module
from dumb_ui.communication_with_system.audio import GetAudio
from dumb_ui.communication_with_system.brightness import GetBrightness, _read_int
from dumb_ui.communication_with_system.power_controller import PowerController
from dumb_ui.communication_with_system.terminal import start_terminal
from dumb_ui.communication_with_system.wifi import wifi_action_runner as runner_module
from dumb_ui.communication_with_system.wifi import wifi_methods
from dumb_ui.communication_with_system.wifi.wifi_action_runner import WifiActionRunner
from dumb_ui.communication_with_system.wifi.wifi_methods import (
    get_saved_ssids,
    query_radio_enabled,
    split_nmcli_line,
)
from dumb_ui.communication_with_system.wifi.wifi_scanner import WifiScanner


def _ensure_qt_app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def _pump_until(predicate, timeout: float = 2.0) -> bool:
    """Process Qt events until `predicate()` holds (for worker-thread callbacks)."""
    import time

    deadline = time.monotonic() + timeout
    while not predicate() and time.monotonic() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.005)
    return predicate()


# --- wifi_methods ----------------------------------------------------------


def test_split_nmcli_line_handles_escapes() -> None:
    assert split_nmcli_line("a:b:c") == ["a", "b", "c"]
    assert split_nmcli_line(r"My\:Net:80:WPA2") == ["My:Net", "80", "WPA2"]
    assert split_nmcli_line("") == [""]
    assert split_nmcli_line("trailing\\\\:x") == ["trailing\\", "x"]


def test_query_radio_enabled(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_check_output(cmd, **kwargs):
        calls.append(cmd)
        return "enabled\n"

    monkeypatch.setattr(
        wifi_methods, "subprocess", SimpleNamespace(check_output=fake_check_output)
    )
    assert query_radio_enabled() is True
    assert calls == [["nmcli", "radio", "wifi"]]

    monkeypatch.setattr(
        wifi_methods,
        "subprocess",
        SimpleNamespace(check_output=lambda *a, **k: "disabled\n"),
    )
    assert query_radio_enabled() is False

    def boom(*a, **k):
        raise subprocess.CalledProcessError(1, "nmcli")

    monkeypatch.setattr(
        wifi_methods, "subprocess", SimpleNamespace(check_output=boom)
    )
    assert query_radio_enabled() is False


def test_get_saved_ssids(monkeypatch) -> None:
    output = (
        "Home Wi-Fi:802-11-wireless\n"
        "Office:802-11-wireless\n"
        "Wired connection:ethernet\n"
        ":no-type\n"
    )
    monkeypatch.setattr(
        wifi_methods,
        "subprocess",
        SimpleNamespace(check_output=lambda *a, **k: output),
    )
    assert get_saved_ssids() == {"Home Wi-Fi", "Office"}

    monkeypatch.setattr(
        wifi_methods,
        "subprocess",
        SimpleNamespace(check_output=lambda *a, **k: (_ for _ in ()).throw(OSError())),
    )
    assert get_saved_ssids() == set()


# --- GetAudio ---------------------------------------------------------------


class _FakeProcessState:
    NotRunning = 0
    Running = 1


class _FakeAudioProcess(QObject):
    readyReadStandardOutput = Signal()
    finished = Signal(int, int)

    ProcessState = _FakeProcessState
    instances: list["_FakeAudioProcess"] = []
    detached_calls: list[list[str]] = []

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        _FakeAudioProcess.instances.append(self)
        self.started_with: tuple[str, list[str]] | None = None
        self._output = b""
        self._running = False
        self.start_count = 0

    @classmethod
    def reset(cls) -> None:
        cls.instances.clear()
        cls.detached_calls.clear()

    def setProcessEnvironment(self, env) -> None:
        pass

    def start(self, program: str, args: list[str]) -> None:
        self.started_with = (program, args)
        self._running = True
        self.start_count += 1

    def state(self):
        return (
            _FakeProcessState.Running if self._running else _FakeProcessState.NotRunning
        )

    def kill(self) -> None:
        self._running = False

    def waitForFinished(self, _msecs: int) -> bool:
        return True

    def readAllStandardOutput(self):
        from PySide6.QtCore import QByteArray

        return QByteArray(self._output)

    @staticmethod
    def startDetached(program: str, args: list[str]) -> bool:
        _FakeAudioProcess.detached_calls.append([program, *args])
        return True


def _finish_volume_process(proc: _FakeAudioProcess, output: bytes) -> None:
    proc._output = output
    proc._running = False
    proc.finished.emit(0, 0)


@pytest.fixture
def audio(monkeypatch):
    _ensure_qt_app()
    _FakeAudioProcess.reset()
    monkeypatch.setattr(audio_module, "QProcess", _FakeAudioProcess)
    return GetAudio()


def test_audio_volume_and_mute_state(audio) -> None:
    pactl, volume_proc = _FakeAudioProcess.instances
    assert pactl.started_with == ("pactl", ["subscribe"])
    assert volume_proc.started_with == (
        "wpctl",
        ["get-volume", "@DEFAULT_AUDIO_SINK@"],
    )

    hits: list[int] = []
    audio.valueChanged.connect(hits.append)

    # default until the first async read completes
    assert audio.get_data() == 50
    assert audio.is_muted() is False

    _finish_volume_process(volume_proc, b"Volume: 0.35 [MUTED]")
    assert audio.get_data() == 35
    assert audio.is_muted() is True
    assert hits == [35]

    _finish_volume_process(volume_proc, b"Volume: 0.80")
    assert audio.get_data() == 80
    assert audio.is_muted() is False
    assert hits == [35, 80]

    # unparsable output falls back to the default volume, keeps mute flag
    _finish_volume_process(volume_proc, b"garbage")
    assert audio.get_data() == 50


def test_audio_set_data_clamps_and_detaches(audio) -> None:
    audio.set_data(150)
    audio.set_data(-5)
    assert _FakeAudioProcess.detached_calls == [
        ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "100%"],
        ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0%"],
    ]

    audio.toggle_mute()
    assert _FakeAudioProcess.detached_calls[-1] == [
        "wpctl",
        "set-mute",
        "@DEFAULT_AUDIO_SINK@",
        "toggle",
    ]


def test_audio_event_triggers_async_volume_refresh(audio) -> None:
    _pactl, volume_proc = _FakeAudioProcess.instances
    assert volume_proc.start_count == 1  # initial read from __init__

    # non-sink event is ignored
    audio.process._output = b"Event 'change' on source-output#1"
    audio.process.readyReadStandardOutput.emit()
    assert volume_proc.start_count == 1

    # sink event while a read is in flight -> refresh deferred
    audio.process._output = b"Event 'change' on sink #42"
    audio.process.readyReadStandardOutput.emit()
    assert volume_proc.start_count == 1
    assert audio._refresh_pending is True

    # finishing the in-flight read applies state and fires the pending refresh
    _finish_volume_process(volume_proc, b"Volume: 0.60")
    assert volume_proc.start_count == 2
    assert audio.get_data() == 60
    assert audio._refresh_pending is False


def test_audio_stop_processes_kills_children(audio) -> None:
    pactl, volume_proc = _FakeAudioProcess.instances
    pactl._running = True
    volume_proc._running = True
    audio._stop_processes()
    assert pactl._running is False
    assert volume_proc._running is False


# --- GetBrightness ----------------------------------------------------------


def _make_backlight(tmp_path: Path, current: int, maximum: int) -> Path:
    backlight = tmp_path / "backlight"
    backlight.mkdir()
    (backlight / "brightness").write_text(str(current))
    (backlight / "max_brightness").write_text(str(maximum))
    return backlight


def test_brightness_reads_percentage(monkeypatch, tmp_path) -> None:
    _ensure_qt_app()
    backlight = _make_backlight(tmp_path, 50, 200)
    monkeypatch.setattr(brightness_module, "_find_backlight_dir", lambda: backlight)

    device = GetBrightness()
    assert device.get_data() == 25


def test_brightness_defaults_without_backlight(monkeypatch, tmp_path) -> None:
    _ensure_qt_app()
    monkeypatch.setattr(brightness_module, "_find_backlight_dir", lambda: None)
    device = GetBrightness()
    assert device.get_data() == 80


def test_brightness_set_data_clamps(monkeypatch, tmp_path) -> None:
    _ensure_qt_app()
    backlight = _make_backlight(tmp_path, 50, 200)
    monkeypatch.setattr(brightness_module, "_find_backlight_dir", lambda: backlight)
    popen_calls: list[list[str]] = []
    monkeypatch.setattr(
        brightness_module,
        "subprocess",
        SimpleNamespace(
            Popen=lambda cmd, **k: popen_calls.append(cmd),
            DEVNULL=subprocess.DEVNULL,
        ),
    )

    device = GetBrightness()
    device.set_data(1000)
    device.set_data(0)
    assert popen_calls == [
        ["brightnessctl", "-q", "set", "100%"],
        ["brightnessctl", "-q", "set", "5%"],
    ]


def test_brightness_change_signal(monkeypatch, tmp_path) -> None:
    _ensure_qt_app()
    backlight = _make_backlight(tmp_path, 50, 200)
    monkeypatch.setattr(brightness_module, "_find_backlight_dir", lambda: backlight)
    device = GetBrightness()

    hits: list[int] = []
    device.valueChanged.connect(hits.append)
    device._on_brightness_changed()
    assert hits == [25]


def test_read_int_fallback(tmp_path) -> None:
    good = tmp_path / "good"
    good.write_text("42")
    assert _read_int(good, 7) == 42
    assert _read_int(tmp_path / "missing", 7) == 7
    bad = tmp_path / "bad"
    bad.write_text("not-a-number")
    assert _read_int(bad, 7) == 7


# --- PowerController ---------------------------------------------------------


def test_power_controller_executes_known_actions(monkeypatch) -> None:
    _ensure_qt_app()
    popen_calls: list[list[str]] = []

    def fake_popen(cmd, **kwargs):
        popen_calls.append(cmd)
        return None

    monkeypatch.setattr(
        power_module, "subprocess", SimpleNamespace(Popen=fake_popen)
    )
    controller = PowerController()

    assert controller.execute("shutdown") is True
    assert controller.execute("reboot") is True
    assert popen_calls[0] == ["systemctl", "poweroff"]
    assert popen_calls[1] == ["systemctl", "reboot", "-i"]


def test_power_controller_unknown_and_failure(monkeypatch) -> None:
    _ensure_qt_app()
    monkeypatch.setattr(
        power_module, "subprocess", SimpleNamespace(Popen=lambda *a, **k: None)
    )
    controller = PowerController()
    assert controller.execute("explode") is False

    def failing_popen(*a, **k):
        raise OSError("no systemctl")

    monkeypatch.setattr(
        power_module, "subprocess", SimpleNamespace(Popen=failing_popen)
    )
    assert controller.execute("shutdown") is False


# --- terminal ----------------------------------------------------------------


def test_start_terminal_prefers_env_and_first_available(monkeypatch) -> None:
    popen_calls: list[tuple[list[str], str]] = []
    monkeypatch.setattr(
        terminal_module.subprocess,
        "Popen",
        lambda cmd, **k: popen_calls.append((cmd, k.get("cwd"))),
    )
    monkeypatch.setattr(
        terminal_module.shutil, "which", lambda name: f"/usr/bin/{name}"
    )
    monkeypatch.delenv("TERMINAL", raising=False)

    start_terminal("~/some dir")
    assert popen_calls[0][0] == ["x-terminal-emulator"]
    assert popen_calls[0][1] == str(Path.home() / "some dir")


def test_start_terminal_env_override(monkeypatch) -> None:
    popen_calls: list[list[str]] = []
    monkeypatch.setattr(
        terminal_module.subprocess, "Popen", lambda cmd, **k: popen_calls.append(cmd)
    )
    monkeypatch.setattr(terminal_module.shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setenv("TERMINAL", "my-custom-term")

    start_terminal("/tmp")
    assert popen_calls[0] == ["my-custom-term"]


def test_start_terminal_env_fallback_when_not_installed(monkeypatch) -> None:
    popen_calls: list[list[str]] = []
    monkeypatch.setattr(
        terminal_module.subprocess, "Popen", lambda cmd, **k: popen_calls.append(cmd)
    )

    def fake_which(name: str) -> str | None:
        return None if name == "my-custom-term" else f"/usr/bin/{name}"

    monkeypatch.setattr(terminal_module.shutil, "which", fake_which)
    monkeypatch.setenv("TERMINAL", "my-custom-term")

    start_terminal("/tmp")
    # $TERMINAL is preferred but missing -> falls back to the first available
    assert popen_calls[0] == ["x-terminal-emulator"]


def test_start_terminal_raises_when_none_installed(monkeypatch) -> None:
    monkeypatch.setattr(terminal_module.shutil, "which", lambda name: None)
    monkeypatch.delenv("TERMINAL", raising=False)
    with pytest.raises(RuntimeError, match="Terminal isn't installed"):
        start_terminal("/tmp")


# --- WifiScanner ---------------------------------------------------------------


def test_wifi_scanner_parse_networks(monkeypatch) -> None:
    _ensure_qt_app()
    scanner = WifiScanner()

    raw = "\n".join(
        [
            "yes:HomeNet:80:WPA2",
            "no:Cafe:60:",
            "no:HomeNet:70:WPA2",  # duplicate ssid ignored
            "no::50:WPA2",  # empty ssid ignored
            "no:Guest:90:WPA2",
            "bad-line",
        ]
    )
    networks, active_sig, active_name = scanner._parse_networks(raw, {"HomeNet"})

    assert active_sig == 80
    assert active_name == "HomeNet"
    assert [n["ssid"] for n in networks] == ["HomeNet", "Guest", "Cafe"]

    home = networks[0]
    assert home["active"] is True
    assert home["signal"] == 80
    assert home["secure"] is True
    assert home["saved"] is True

    guest = networks[1]
    assert guest["active"] is False
    assert guest["saved"] is False
    assert guest["signal"] == 90

    cafe = networks[2]
    assert cafe["secure"] is False  # empty SECURITY field


def test_wifi_scanner_scan_args_and_rescan(monkeypatch) -> None:
    _ensure_qt_app()
    started: list[list[str]] = []
    monkeypatch.setattr(
        WifiScanner, "start_nmcli", lambda self, args: started.append(args)
    )
    scanner = WifiScanner()

    scanner.scan(rescan=False)
    scanner.scan(rescan=True)
    assert started == [
        ["-t", "-f", "ACTIVE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list"],
        ["-t", "-f", "ACTIVE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "yes"],
    ]


# --- WifiActionRunner -----------------------------------------------------------


@pytest.fixture
def action_runner(monkeypatch):
    _ensure_qt_app()
    started: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(
        WifiActionRunner,
        "start_nmcli",
        lambda self, args: started.append((self._last_action, args)),
    )
    runner = WifiActionRunner()
    return runner, started


def test_action_runner_connect_variants(action_runner, monkeypatch) -> None:
    runner, started = action_runner
    monkeypatch.setattr(runner_module, "get_saved_ssids", lambda: {"SavedNet"})

    runner.connect_network("SavedNet")  # saved + no password -> con up
    assert _pump_until(lambda: len(started) >= 1)
    assert started[-1] == ("connect", ["con", "up", "SavedNet"])

    runner.connect_network("NewNet", "pw123")
    assert _pump_until(lambda: len(started) >= 2)
    assert started[-1] == (
        "connect",
        ["dev", "wifi", "connect", "NewNet", "password", "pw123"],
    )

    runner.connect_network("OpenNet")
    assert _pump_until(lambda: len(started) >= 3)
    assert started[-1] == ("connect", ["dev", "wifi", "connect", "OpenNet"])


def test_action_runner_disconnect_and_radio(action_runner) -> None:
    runner, started = action_runner

    runner.disconnect_network("HomeNet")
    assert started[-1] == ("disconnect", ["con", "down", "HomeNet"])

    runner.set_radio(True)
    assert started[-1] == ("radio_on", ["radio", "wifi", "on"])
    runner.set_radio(False)
    assert started[-1] == ("radio_off", ["radio", "wifi", "off"])


# --- WifiMonitor -----------------------------------------------------------------


def test_wifi_monitor_debounces_events(monkeypatch) -> None:
    _ensure_qt_app()
    monkeypatch.setattr(
        "dumb_ui.communication_with_system.base_wifi.BaseWifiProcess.start_nmcli",
        lambda self, args: None,
    )
    from dumb_ui.communication_with_system.wifi.wifi_monitor import WifiMonitor

    monitor = WifiMonitor(debounce_ms=50)
    hits: list[int] = []
    monitor.networkEvent.connect(lambda: hits.append(1))

    assert monitor._debounce_timer.isActive() is False
    monitor._on_output()
    monitor._on_output()
    assert monitor._debounce_timer.isActive() is True

    import time

    deadline = time.monotonic() + 2
    while not hits and time.monotonic() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.01)
    assert hits == [1]  # debounced into a single event

    monitor.stop()


# --- GetWifi ---------------------------------------------------------------------


class _FakeScanner(QObject):
    scanCompleted = Signal(list, int, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.scan_calls: list[bool] = []

    def scan(self, rescan: bool = False) -> None:
        self.scan_calls.append(rescan)


class _FakeMonitor(QObject):
    networkEvent = Signal()

    def __init__(self, debounce_ms: int = 350, parent: QObject | None = None) -> None:
        super().__init__(parent)


class _FakeActions(QObject):
    actionCompleted = Signal(str, bool)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.calls: list[tuple[str, tuple]] = []

    def connect_network(self, ssid: str, password: str = "") -> None:
        self.calls.append(("connect", (ssid, password)))

    def disconnect_network(self, ssid: str) -> None:
        self.calls.append(("disconnect", (ssid,)))

    def set_radio(self, enabled: bool) -> None:
        self.calls.append(("radio", (enabled,)))


@pytest.fixture
def wifi_env(monkeypatch):
    _ensure_qt_app()
    import dumb_ui.communication_with_system.wifi.wifi as wifi_module

    state = {"enabled": True}
    monkeypatch.setattr(wifi_module, "query_radio_enabled", lambda: state["enabled"])
    monkeypatch.setattr(wifi_module, "WifiScanner", _FakeScanner)
    monkeypatch.setattr(wifi_module, "WifiMonitor", _FakeMonitor)
    monkeypatch.setattr(wifi_module, "WifiActionRunner", _FakeActions)
    device = wifi_module.GetWifi()
    return device, state


def test_getwifi_lifecycle(wifi_env) -> None:
    device, state = wifi_env
    scanner = device._scanner  # type: ignore[attr-defined]
    actions = device._actions  # type: ignore[attr-defined]

    # constructor refresh polls the radio off-thread, then scans once
    assert _pump_until(lambda: scanner.scan_calls == [False])
    assert device.isWifiEnabled() is True
    assert device.get_data() == 0
    assert device.get_active_ssid() == ""
    assert device.get_networks() == []

    value_hits: list[int] = []
    nets_hits: list[int] = []
    device.valueChanged.connect(value_hits.append)
    device.networksUpdated.connect(lambda: nets_hits.append(1))

    scanner.scanCompleted.emit(
        [{"ssid": "HomeNet", "signal": 75, "active": True}], 75, "HomeNet"
    )
    assert device.get_data() == 75
    assert device.get_active_ssid() == "HomeNet"
    assert device.get_networks()[0]["ssid"] == "HomeNet"
    assert value_hits == [75]
    assert nets_hits == [1]

    # radio off clears everything
    radio_hits: list[int] = []
    device.radioChanged.connect(lambda: radio_hits.append(1))
    state["enabled"] = False  # nmcli agrees the radio is off
    device.set_radio(False)
    assert device.isWifiEnabled() is False
    assert device.get_data() == 0
    assert device.get_networks() == []
    assert radio_hits == [1]
    assert actions.calls[-1] == ("radio", (False,))

    # refresh while disabled stays cleared and does not scan
    device.refresh(rescan=True)
    _pump_until(lambda: False, timeout=0.1)  # let the off-thread poll settle
    QCoreApplication.processEvents()
    assert scanner.scan_calls == [False]
    assert radio_hits == [1]

    # external radio change is picked up on refresh
    state["enabled"] = True
    device.refresh(rescan=True)
    assert _pump_until(lambda: scanner.scan_calls == [False, True])
    assert device.isWifiEnabled() is True
    assert radio_hits == [1, 1]


def test_getwifi_actions_and_radio_wakeup(wifi_env, monkeypatch) -> None:
    device, _state = wifi_env
    actions = device._actions  # type: ignore[attr-defined]
    scanner = device._scanner  # type: ignore[attr-defined]
    assert _pump_until(lambda: scanner.scan_calls == [False])

    device.set_data("CafeNet", "pw")
    device.disconnect_wifi("OldNet")
    assert actions.calls[-2:] == [
        ("connect", ("CafeNet", "pw")),
        ("disconnect", ("OldNet",)),
    ]

    # radio_on action completion schedules the wakeup rescan
    device.set_radio(True)
    assert device._radio_wakeup_timer.isActive() is False  # type: ignore[attr-defined]
    actions.actionCompleted.emit("radio_on", True)
    assert device._radio_wakeup_timer.isActive() is True  # type: ignore[attr-defined]
    assert _pump_until(lambda: scanner.scan_calls == [False, False])

    # radio_off completion does not schedule wakeup
    device._radio_wakeup_timer.stop()  # type: ignore[attr-defined]
    actions.actionCompleted.emit("radio_off", True)
    assert device._radio_wakeup_timer.isActive() is False  # type: ignore[attr-defined]
