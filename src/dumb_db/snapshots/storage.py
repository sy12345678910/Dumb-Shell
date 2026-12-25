import os
from pathlib import Path

from pydantic import BaseModel, ValidationError

from dumb_db.snapshots.repository import (
    DEFAULT_SNAPSHOT_DIR,
    SnapshotRepository,
    UiSnapshotRepository,
)
from shared.snapshot_schemas import SNAPSHOT_SCHEMAS


class SnapshotStorageFacade:
    """Facade over UI/agent snapshot repositories, validated by shared schemas."""

    def __init__(self, base_dir: str | os.PathLike[str] | None = None) -> None:
        root = Path(base_dir) if base_dir else DEFAULT_SNAPSHOT_DIR
        self._repositories: dict[str, SnapshotRepository] = {
            "ui": UiSnapshotRepository(root),
        }

    @staticmethod
    def _schema_for(owner: str, name: str) -> type[BaseModel]:
        schema = SNAPSHOT_SCHEMAS.get((owner, name))
        if schema is None:
            raise ValueError(f"Unknown snapshot '{owner}/{name}'")
        return schema

    async def get_snapshot(self, owner: str, name: str) -> str | None:
        """Return the stored JSON payload or None when missing/invalid."""
        schema = self._schema_for(owner, name)
        repository = self._repositories.get(owner)
        if repository is None:
            raise ValueError(f"Unknown snapshot owner: {owner!r}")
        raw = repository.load(name)
        if raw is None:
            return None
        try:
            schema.model_validate_json(raw)
        except ValidationError:
            return None
        return raw

    async def save_snapshot(self, owner: str, name: str, payload_json: str) -> bool:
        """Validate and persist a snapshot payload."""
        schema = self._schema_for(owner, name)
        repository = self._repositories.get(owner)
        if repository is None:
            raise ValueError(f"Unknown snapshot owner: {owner!r}")
        try:
            model = schema.model_validate_json(payload_json)
        except ValidationError:
            return False
        repository.save(name, model.model_dump_json())
        return True

    async def delete_snapshot(self, owner: str, name: str) -> bool:
        self._schema_for(owner, name)
        repository = self._repositories.get(owner)
        if repository is None:
            raise ValueError(f"Unknown snapshot owner: {owner!r}")
        return repository.delete(name)
