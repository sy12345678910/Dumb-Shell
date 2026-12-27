import asyncio
import signal

from dumb_system.dbus_api import SystemServer


async def _run() -> None:
    server = SystemServer()
    loop = asyncio.get_running_loop()
    stop_task: asyncio.Task[None] | None = None

    def _request_stop() -> None:
        nonlocal stop_task
        stop_task = asyncio.create_task(server.stop())

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _request_stop)

    await server.run_forever()
    if stop_task is not None:
        await asyncio.gather(stop_task, return_exceptions=True)


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
