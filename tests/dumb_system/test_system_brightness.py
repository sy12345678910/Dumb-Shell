"""Tests for dumb_system.hardware.brightness.BrightnessController."""

import asyncio

import pytest

from dumb_system.hardware import _proc
from dumb_system.hardware import brightness as brightness_module
from dumb_system.hardware.brightness import BrightnessController


@pytest.fixture
def backlight(tmp_path, monkeypatch):
    bl = tmp_path / "backlight"
    bl.mkdir()
    (bl / "max_brightness").write_text("1000")
    (bl / "brightness").write_text("500")
    monkeypatch.setattr(brightness_module, "_find_backlight_dir", lambda: bl)
    return bl


@pytest.mark.asyncio
async def test_get_returns_percent(backlight) -> None:
    controller = BrightnessController(lambda _v: None)
    assert await controller.get() == 50
    await controller.aclose()


@pytest.mark.asyncio
async def test_get_defaults_without_backlight(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(brightness_module, "_find_backlight_dir", lambda: None)
    controller = BrightnessController(lambda _v: None)
    assert await controller.get() == 80
    await controller.aclose()


@pytest.mark.asyncio
async def test_set_runs_brightnessctl_and_emits_change(backlight, monkeypatch) -> None:
    emitted: list[int] = []
    calls: list[tuple[str, ...]] = []

    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        calls.append(cmd)
        (backlight / "brightness").write_text("800")
        return 0, "", ""

    monkeypatch.setattr(_proc, "run", fake_run)
    controller = BrightnessController(emitted.append)

    assert await controller.set(300) is True  # clamped to 100
    assert calls[-1] == ("brightnessctl", "-q", "set", "100%")

    await asyncio.sleep(0.3)
    assert emitted[-1] == 80
    await controller.aclose()


@pytest.mark.asyncio
async def test_set_returns_false_on_nonzero_exit(backlight, monkeypatch) -> None:
    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        return 1, "", "brightnessctl: permission denied"

    monkeypatch.setattr(_proc, "run", fake_run)
    controller = BrightnessController(lambda _v: None)

    assert await controller.set(60) is False
    await controller.aclose()
