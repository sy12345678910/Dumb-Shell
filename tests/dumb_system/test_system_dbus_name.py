"""SystemServer exits instead of running when the org.dumbshell.System bus name is taken."""

import pytest
from dbus_fast import RequestNameReply

from dumb_system import dbus_api
from dumb_system.dbus_api import SystemServer
from fake_bus import FakeMessageBus
from fake_system import StubSystemManager


def _use_bus(monkeypatch, reply: RequestNameReply) -> FakeMessageBus:
    bus = FakeMessageBus(reply)
    monkeypatch.setattr(dbus_api, "MessageBus", lambda: bus)
    return bus


@pytest.mark.asyncio
async def test_start_exits_when_name_is_taken(monkeypatch) -> None:
    bus = _use_bus(monkeypatch, RequestNameReply.EXISTS)
    manager = StubSystemManager()
    server = SystemServer(manager=manager)

    with pytest.raises(SystemExit) as exc_info:
        await server.start()

    assert exc_info.value.code == 1
    assert bus.disconnected is True
    assert server._bus is None
    assert manager.started is False


@pytest.mark.asyncio
async def test_start_runs_manager_when_name_is_owned(monkeypatch) -> None:
    bus = _use_bus(monkeypatch, RequestNameReply.PRIMARY_OWNER)
    manager = StubSystemManager()
    server = SystemServer(manager=manager)

    await server.start()

    assert server._bus is bus
    assert manager.started is True
    await server.stop()
    assert manager.closed is True
