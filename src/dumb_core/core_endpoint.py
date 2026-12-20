import asyncio
import signal
from dumb_core.api_get import CoreDBusServer
from dumb_core.engine import DumbCoreEngine
from dumb_core.plugins.plugins import LinuxSystemPlugin

async def _run() -> None:
    engine = DumbCoreEngine()
    plugin = LinuxSystemPlugin()
    await engine.initialize()
    engine.register_plugin(plugin)
    server = CoreDBusServer(engine=engine)
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(server.stop()))

    await server.run_forever()

def main() -> None:
    asyncio.run(_run())

if __name__ == "__main__":
    main()
