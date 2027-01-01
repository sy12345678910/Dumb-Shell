import multiprocessing

from dumb_core import core_endpoint
from dumb_db import db_endpoint
from dumb_system import system_endpoint
from dumb_ui import ui_endpoint


def main() -> None:
    processes = [
        multiprocessing.Process(target=db_endpoint.main),
        multiprocessing.Process(target=system_endpoint.main),
        multiprocessing.Process(target=core_endpoint.main),
        multiprocessing.Process(target=ui_endpoint.main),
    ]

    for process in processes:
        process.start()

    for process in processes:
        process.join()


if __name__ == "__main__":
    main()
