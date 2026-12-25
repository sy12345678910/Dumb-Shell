import os
import re
from pathlib import Path

_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]+$")

DEFAULT_SNAPSHOT_DIR = (
    Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser()
    / "dumb_shell"
    / "snapshots"
)


class SnapshotRepository:
    """Stores one JSON document per snapshot name inside a single directory."""

    def __init__(self, directory: str | os.PathLike[str]) -> None:
        self._directory = Path(directory).expanduser()

    @staticmethod
    def _path_for(directory: Path, name: str) -> Path:
        if not _NAME_RE.match(name):
            raise ValueError(f"Invalid snapshot name: {name!r}")
        return directory / f"{name}.json"

    def load(self, name: str) -> str | None:
        """Return the raw JSON payload or None when the snapshot does not exist."""
        path = self._path_for(self._directory, name)
        if not path.is_file():
            return None
        return path.read_text(encoding="utf-8")

    def save(self, name: str, payload_json: str) -> None:
        """Atomically write a JSON payload for the given snapshot name."""
        path = self._path_for(self._directory, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(payload_json, encoding="utf-8")
        os.replace(tmp_path, path)

    def delete(self, name: str) -> bool:
        path = self._path_for(self._directory, name)
        if not path.is_file():
            return False
        path.unlink()
        return True


class UiSnapshotRepository(SnapshotRepository):
    """Snapshots owned by the UI process (settings, ...)."""

    def __init__(self, base_dir: str | os.PathLike[str] | None = None) -> None:
        super().__init__(Path(base_dir) / "ui" if base_dir else DEFAULT_SNAPSHOT_DIR / "ui")
