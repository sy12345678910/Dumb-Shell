"""Dead event streams are restarted with backoff, and every exit is logged."""

import asyncio
import logging
from collections.abc import Callable

import pytest

from dumb_system.hardware import _proc, _supervise, audio
from dumb_system.hardware.audio import AudioController
from dumb_system.hardware.manager import SystemManager
from dumb_system.hardware.wifi.monitor import WifiMonitor
from dumb_system.wm.null_wm import NullWmAdapter
from shared.system_schemas import AudioStateSchema
from shared.wm_schemas import WmEventSchema


async def _until(condition: Callable[[], bool]) -> None:
    async with asyncio.timeout(3):
        while not condition():  # noqa: ASYNC110 - no event to wait on
            await asyncio.sleep(0.01)


@pytest.fixture
def fast_restart(monkeypatch) -> None:
    monkeypatch.setattr(_supervise, "INITIAL_DELAY", 0.01)
    monkeypatch.setattr(_supervise, "MAX_DELAY", 0.04)


@pytest.fixture
def shell_stream(monkeypatch):
    """Replace long-lived commands with a shell script; records the spawned processes."""
    processes: list[asyncio.subprocess.Process] = []
    real_spawn = _proc.spawn_streaming

    def install(script: str) -> list[asyncio.subprocess.Process]:
        async def spawn(*cmd: str, **kwargs) -> asyncio.subprocess.Process:
            processes.append(await real_spawn("sh", "-c", script, **kwargs))
            return processes[-1]

        monkeypatch.setattr(_proc, "spawn_streaming", spawn)
        return processes

    return install


def _restarts(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if "restarting in" in r.getMessage()]


async def test_backoff_doubles_up_to_the_limit(fast_restart, caplog) -> None:
    async def run_stream() -> str:
        raise OSError("gone")

    task = asyncio.create_task(_supervise.keep_running("stream", run_stream))
    await _until(lambda: len(_restarts(caplog)) >= 4)
    task.cancel()

    assert [message.rsplit(" in ", 1)[1] for message in _restarts(caplog)[:4]] == [
        "0.01 s",
        "0.02 s",
        "0.04 s",
        "0.04 s",
    ]
    assert "OSError('gone')" in _restarts(caplog)[0]


async def test_backoff_starts_over_after_a_stable_run(fast_restart, monkeypatch, caplog) -> None:
    monkeypatch.setattr(_supervise, "STABLE_AFTER", 0.05)
    runs = 0

    async def run_stream() -> str:
        nonlocal runs
        runs += 1
        if runs == 3:
            await asyncio.sleep(0.1)
        return "ended"

    task = asyncio.create_task(_supervise.keep_running("stream", run_stream))
    await _until(lambda: len(_restarts(caplog)) >= 3)
    task.cancel()

    assert [message.rsplit(" in ", 1)[1] for message in _restarts(caplog)[:3]] == [
        "0.01 s",
        "0.02 s",
        "0.01 s",
    ]


async def test_audio_resubscribes_and_rereads_the_volume(
    fast_restart, shell_stream, monkeypatch, caplog
) -> None:
    volume = 10

    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        return 0, f"Volume: {volume / 100}\n", ""

    monkeypatch.setattr(_proc, "run", fake_run)
    # Keep the debounce shorter than the restart delay, as it is outside tests.
    monkeypatch.setattr(audio, "_REFRESH_DELAY", 0.001)
    processes = shell_stream("exit 3")
    states: list[AudioStateSchema] = []
    controller = AudioController(states.append)

    await controller.start()
    await _until(lambda: len(processes) >= 2)
    volume = 70  # changes while no subscription is alive
    await _until(lambda: controller.state.volume == 70)
    await controller.aclose()

    assert "'pactl subscribe' stopped (exit code 3)" in _restarts(caplog)[0]
    assert all(process.returncode is not None for process in processes)


async def test_wifi_monitor_restarts_and_reports_events(fast_restart, shell_stream, caplog) -> None:
    processes = shell_stream("echo connected")
    events: list[None] = []
    monitor = WifiMonitor(lambda: events.append(None), debounce=0.001)

    await monitor.start()
    await _until(lambda: len(processes) >= 3 and len(events) >= 2)
    await monitor.aclose()

    assert "'nmcli monitor' stopped (exit code 0)" in _restarts(caplog)[0]


async def test_closing_a_monitor_kills_its_process(shell_stream) -> None:
    processes = shell_stream("exec sleep 30")
    monitor = WifiMonitor(lambda: None)

    await monitor.start()
    await _until(lambda: bool(processes))
    await asyncio.sleep(0.05)
    await monitor.aclose()

    assert processes[0].returncode is not None


class _Idle:
    async def start(self) -> None:
        pass

    async def aclose(self) -> None:
        pass


class _DroppingWm(NullWmAdapter):
    emits_events = True

    def __init__(self) -> None:
        self.listens = 0

    async def listen_events(self, callback) -> None:
        self.listens += 1
        if self.listens < 3:
            raise OSError("compositor went away")
        await asyncio.Event().wait()


def _idle_manager() -> SystemManager:
    manager = SystemManager()
    manager.audio = manager.brightness = manager.wifi = _Idle()  # type: ignore[assignment]
    return manager


async def test_manager_reconnects_wm_events_and_asks_for_a_resync(fast_restart, caplog) -> None:
    manager = _idle_manager()
    manager.wm = wm = _DroppingWm()
    events: list[WmEventSchema] = []
    manager.on_wm_event = events.append

    await manager.start()
    await _until(lambda: wm.listens == 3)
    await manager.aclose()

    assert [event.event_type for event in events] == ["resync", "resync"]
    assert len(_restarts(caplog)) == 2


async def test_manager_does_not_listen_without_an_event_stream(caplog) -> None:
    caplog.set_level(logging.WARNING)
    manager = _idle_manager()
    manager.wm = NullWmAdapter()

    await manager.start()
    await asyncio.sleep(0.02)
    await manager.aclose()

    assert _restarts(caplog) == []
