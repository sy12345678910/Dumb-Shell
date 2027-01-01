"""Tests for dumb_system.hardware.audio.AudioController (nmcli/wpctl faked)."""

import asyncio

import pytest

from dumb_system.hardware import _proc
from dumb_system.hardware.audio import AudioController
from shared.system_schemas import AudioStateSchema


@pytest.mark.asyncio
async def test_refresh_volume_parses_wpctl_output(monkeypatch) -> None:
    states: list[AudioStateSchema] = []

    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        assert cmd[:2] == ("wpctl", "get-volume")
        return 0, "Volume: 0.42 [MUTED]\n", ""

    monkeypatch.setattr(_proc, "run", fake_run)
    controller = AudioController(states.append)

    await controller._refresh_volume()
    assert states == [AudioStateSchema(volume=42, muted=True)]

    await controller._refresh_volume()
    assert len(states) == 1  # unchanged state is not re-emitted
    await controller.aclose()


@pytest.mark.asyncio
async def test_set_volume_clamps_and_refreshes(monkeypatch) -> None:
    calls: list[tuple[str, ...]] = []
    states: list[AudioStateSchema] = []
    volume_out = "Volume: 0.10\n"

    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        calls.append(cmd)
        if cmd[1] == "set-volume":
            nonlocal volume_out
            volume_out = "Volume: 0.80\n"
            return 0, "", ""
        return 0, volume_out, ""

    monkeypatch.setattr(_proc, "run", fake_run)
    controller = AudioController(states.append)

    assert await controller.set_volume(250) is True
    assert calls[-1] == ("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "100%")

    await asyncio.sleep(0.3)  # let the debounced refresh run
    assert controller.state.volume == 80
    assert states[-1].volume == 80
    await controller.aclose()


@pytest.mark.asyncio
async def test_toggle_mute_returns_false_on_failure(monkeypatch) -> None:
    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        raise OSError("wpctl missing")

    monkeypatch.setattr(_proc, "run", fake_run)
    controller = AudioController(lambda _s: None)

    assert await controller.toggle_mute() is False
    await controller.aclose()


@pytest.mark.asyncio
async def test_set_volume_returns_false_on_nonzero_exit(monkeypatch) -> None:
    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        return 1, "", "wpctl: no such sink"

    monkeypatch.setattr(_proc, "run", fake_run)
    controller = AudioController(lambda _s: None)

    assert await controller.set_volume(40) is False
    await controller.aclose()


@pytest.mark.asyncio
async def test_toggle_mute_returns_false_on_nonzero_exit(monkeypatch) -> None:
    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        return 1, "", "wpctl: no such sink"

    monkeypatch.setattr(_proc, "run", fake_run)
    controller = AudioController(lambda _s: None)

    assert await controller.toggle_mute() is False
    await controller.aclose()
