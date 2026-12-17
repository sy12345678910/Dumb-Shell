import json
from abc import ABCMeta, abstractmethod
from pathlib import Path

from pydantic import BaseModel
from PySide6.QtCore import QObject


class QABCMeta(type(QObject), ABCMeta):
    pass


class BaseSnapshot(QObject, metaclass=QABCMeta):
    """Base strategy for collecting and applying validated state snapshots."""

    def __init__(
        self,
        parent: QObject | None = None,
        snapshot_path: str | Path = "~/.config/dumb_shell/snapshot.json",
    ) -> None:
        super().__init__(parent)
        self.snapshot_path = Path(snapshot_path).expanduser()
        self.snapshot: BaseModel | None = None

    @abstractmethod
    def collect_data_for_snapshot(self) -> BaseModel:
        """Read the current state from the system."""

    @abstractmethod
    def apply_snapshot(self, snapshot: BaseModel) -> None:
        """Apply a validated snapshot to the system."""

    def make_snapshot(self) -> BaseModel:
        """Collect, validate, and save the current state."""
        snapshot = self.collect_data_for_snapshot()

        if not isinstance(snapshot, BaseModel):
            raise TypeError("collect_data_for_snapshot must return a Pydantic model")

        self.snapshot = snapshot
        self.snapshot_path.parent.mkdir(parents=True, exist_ok=True)

        with self.snapshot_path.open("w", encoding="utf-8") as file:
            json.dump(snapshot.model_dump(mode="json"), file, indent=4)

        return snapshot

    def load_snapshot(self) -> BaseModel:
        """Load snapshot.json, validate it, and apply it to the system."""
        with self.snapshot_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        snapshot_type = type(self.collect_data_for_snapshot())
        snapshot = snapshot_type.model_validate(data)
        self.snapshot = snapshot
        self.apply_snapshot(snapshot)
        return snapshot