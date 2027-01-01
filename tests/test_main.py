"""`python src/main.py` starts every service."""

import multiprocessing
import runpy
from pathlib import Path


def test_running_the_script_starts_all_services(monkeypatch) -> None:
    started: list[str] = []

    class _FakeProcess:
        def __init__(self, target) -> None:
            self._name = target.__module__

        def start(self) -> None:
            started.append(self._name)

        def join(self) -> None:
            pass

    monkeypatch.setattr(multiprocessing, "Process", _FakeProcess)

    runpy.run_path(str(Path(__file__).parents[1] / "src" / "main.py"), run_name="__main__")

    assert started == [
        "dumb_db.db_endpoint",
        "dumb_system.system_endpoint",
        "dumb_core.core_endpoint",
        "dumb_ui.ui_endpoint",
    ]
