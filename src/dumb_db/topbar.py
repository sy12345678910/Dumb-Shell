import logging
import os
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from shared.top_bar_schema import TopBarLayoutSchema, ZoneName

logger = logging.getLogger(__name__)

TOP_BAR_FILE_NAME = "TopBar.json"
TOP_BAR_BACKUP_SUFFIX = ".bak"
DEFAULT_CONFIG_ROOT = Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser()

_zone_adapter = TypeAdapter(ZoneName)


class TopBarRepository:
    """Stores the TopBar layout document in a single JSON file."""

    def __init__(self, directory: str | os.PathLike[str]) -> None:
        self._path = Path(directory).expanduser() / "dumb_shell" / TOP_BAR_FILE_NAME

    def load(self) -> str | None:
        """Return the raw JSON payload or None when the file does not exist."""
        if not self._path.is_file():
            return None
        return self._path.read_text(encoding="utf-8")

    def save(self, payload_json: str) -> None:
        """Atomically write the JSON payload."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._path.with_suffix(".tmp")
        tmp_path.write_text(payload_json, encoding="utf-8")
        os.replace(tmp_path, self._path)

    def preserve_corrupt(self) -> Path:
        """Move the current file aside as `TopBar.json.bak` and return the backup path.

        An earlier backup, if any, is replaced.
        """
        backup = self._path.with_name(self._path.name + TOP_BAR_BACKUP_SUFFIX)
        os.replace(self._path, backup)
        return backup


class TopBarStorageFacade:
    """Async facade over TopBar.json, validated by TopBarLayoutSchema."""

    def __init__(self, directory: str | os.PathLike[str] | None = None) -> None:
        root = Path(directory) if directory else DEFAULT_CONFIG_ROOT
        self._repository = TopBarRepository(root)

    async def get_layout(self) -> TopBarLayoutSchema | None:
        """Return the stored layout or None when missing/invalid."""
        raw = self._repository.load()
        if raw is None:
            return None
        try:
            return TopBarLayoutSchema.model_validate_json(raw)
        except ValidationError:
            backup = self._repository.preserve_corrupt()
            logger.exception("Invalid TopBar layout; moved the corrupt file to %s", backup)
            return None

    async def load_layout(self) -> TopBarLayoutSchema:
        """Return the stored layout, persisting schema defaults when missing."""
        layout = await self.get_layout()
        if layout is None:
            layout = TopBarLayoutSchema()
            await self.save_layout(layout)
        return layout

    async def save_layout(self, layout: TopBarLayoutSchema) -> bool:
        self._repository.save(layout.model_dump_json())
        return True

    async def move_item(
        self,
        item_id: str,
        target_zone: ZoneName,
        index: int | None = None,
    ) -> TopBarLayoutSchema:
        """Move an item between zones, persist, and return the new layout."""
        zone = _zone_adapter.validate_python(target_zone)
        layout = await self.load_layout()
        layout.move_item(item_id, zone, index)
        await self.save_layout(layout)
        return layout
