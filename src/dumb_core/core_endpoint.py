import asyncio
import signal

from dumb_core.agent_config import AgentConfigStore
from dumb_core.api_get import CoreDBusServer
from dumb_core.engine import DumbCoreEngine
from dumb_core.long_term_memory import LongTermMemory
from dumb_db.client import DumbDbClient


async def _run() -> None:
    db_client = DumbDbClient()
    engine = DumbCoreEngine(
        config_store=AgentConfigStore(client=db_client),
        memory=LongTermMemory(client=db_client),
        chat_exists=db_client.chat_exists,
    )
    await engine.initialize()
    server = CoreDBusServer(engine=engine)
    loop = asyncio.get_running_loop()
    stop_tasks: list[asyncio.Task[None]] = []

    def _request_stop() -> None:
        stop_tasks.append(asyncio.create_task(server.stop()))

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _request_stop)

    try:
        await server.run_forever()
    finally:
        engine.stop("Daemon shutting down")
        if stop_tasks:
            await asyncio.gather(*stop_tasks, return_exceptions=True)
        await db_client.close()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
