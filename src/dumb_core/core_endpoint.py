import asyncio
import signal

from dumb_core.agent_config import AgentConfigStore
from dumb_core.api_get import CoreDBusServer
from dumb_core.engine import DumbCoreEngine
from dumb_core.long_term_memory import LongTermMemory
from dumb_core.plugins._wm_client import close_system_client
from dumb_core.undo_tracker import UndoTracker
from dumb_db.client import DumbDbClient
from dumb_system.client import DumbSystemClient


async def _run() -> None:
    db_client = DumbDbClient()
    system_client = DumbSystemClient()
    engine = DumbCoreEngine(
        config_store=AgentConfigStore(client=db_client),
        memory=LongTermMemory(client=db_client),
        chat_exists=db_client.chat_exists,
        load_messages=db_client.get_messages,
        undo_tracker=UndoTracker(db_client=db_client, system_client=system_client),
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
        await system_client.close()
        await close_system_client()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
