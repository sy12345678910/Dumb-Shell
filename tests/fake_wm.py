"""Fakes for dumb_system.wm tests: canned UNIX-socket IPC servers."""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable

from dumb_system.wm.parsers.sway_parser import encode_message

Handler = Callable[
    [asyncio.StreamReader, asyncio.StreamWriter], Awaitable[None]
]


@contextlib.asynccontextmanager
async def serve_unix(path, handler: Handler):
    """Run a UNIX server; `handler(reader, writer)` serves each connection."""
    connections = 0

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        nonlocal connections
        connections += 1
        try:
            await handler(reader, writer)
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    server = await asyncio.start_unix_server(handle, path=str(path))
    try:
        yield connections
    finally:
        server.close()
        await server.wait_closed()


def i3_reply(msg_type: int, payload: bytes = b"") -> bytes:
    return encode_message(msg_type, payload)


async def read_i3_message(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    """Read one i3-ipc framed message; returns (msg_type, payload)."""
    from dumb_system.wm.parsers.sway_parser import decode_header

    header = await reader.readexactly(14)
    msg_type, length = decode_header(header)
    payload = await reader.readexactly(length) if length else b""
    return msg_type, payload
