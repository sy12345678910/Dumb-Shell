"""Stand-in for dbus_fast.aio.MessageBus that records exports and name requests."""

from dbus_fast import NameFlag, RequestNameReply


class FakeMessageBus:
    def __init__(self, reply: RequestNameReply = RequestNameReply.PRIMARY_OWNER) -> None:
        self.reply = reply
        self.exported: list[str] = []
        self.requested: list[tuple[str, NameFlag]] = []
        self.disconnected = False

    async def connect(self) -> "FakeMessageBus":
        return self

    def export(self, path: str, _interface: object) -> None:
        self.exported.append(path)

    async def request_name(self, name: str, flags: NameFlag = NameFlag.NONE) -> RequestNameReply:
        self.requested.append((name, flags))
        return self.reply

    def disconnect(self) -> None:
        self.disconnected = True
