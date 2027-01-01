"""DbServer exits instead of running when the org.dumbshell.Db bus name is taken."""

import pytest
from dbus_fast import NameFlag, RequestNameReply

from dumb_db import dbus_api
from dumb_db.dbus_api import DbInterface, DbServer
from fake_bus import FakeMessageBus


def _use_bus(monkeypatch, reply: RequestNameReply) -> FakeMessageBus:
    bus = FakeMessageBus(reply)
    monkeypatch.setattr(dbus_api, "MessageBus", lambda: bus)
    return bus


@pytest.mark.asyncio
async def test_start_exits_when_name_is_taken(monkeypatch) -> None:
    bus = _use_bus(monkeypatch, RequestNameReply.EXISTS)
    server = DbServer(interface=DbInterface())

    with pytest.raises(SystemExit) as exc_info:
        await server.start()

    assert exc_info.value.code == 1
    assert bus.disconnected is True
    assert server._bus is None


@pytest.mark.asyncio
async def test_start_requests_name_without_queueing(monkeypatch) -> None:
    bus = _use_bus(monkeypatch, RequestNameReply.PRIMARY_OWNER)
    server = DbServer(interface=DbInterface())

    await server.start()

    assert bus.requested == [(server.service_name, NameFlag.DO_NOT_QUEUE)]
    assert bus.exported == [server.object_path]
    assert server._bus is bus
    await server.stop()
