import os
import re
from pathlib import Path

_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]+$")

DEFAULT_SNAPSHOT_DIR = (
    Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser() / "dumb_shell"
)


def _path_for(directory: Path, name: str) -> Path:
    if not _NAME_RE.match(name):
        raise ValueError(f"Invalid snapshot name: {name!r}")
    return directory / f"{name}.json"


def _write_private(path: Path, payload_json: str) -> None:
    """Create `path` with mode 0600 before writing, so the secret is never world-readable."""
    path.unlink(missing_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(payload_json)


class SnapshotRepository:
    """Stores one JSON document per snapshot name inside a single directory."""

    def __init__(self, directory: str | os.PathLike[str]) -> None:
        self._directory = Path(directory).expanduser()

    def load(self, name: str) -> str | None:
        """Return the raw JSON payload or None when the snapshot does not exist."""
        path = _path_for(self._directory, name)
        if not path.is_file():
            return None
        return path.read_text(encoding="utf-8")

    def save(self, name: str, payload_json: str) -> None:
        """Atomically write a JSON payload for the given snapshot name."""
        path = _path_for(self._directory, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp")
        _write_private(tmp_path, payload_json)
        os.replace(tmp_path, path)

    def delete(self, name: str) -> bool:
        path = _path_for(self._directory, name)
        if not path.is_file():
            return False
        path.unlink()
        return True


class UiSnapshotRepository(SnapshotRepository):
    """Snapshots owned by the UI process (settings, ...)."""

    def __init__(self, base_dir: str | os.PathLike[str] | None = None) -> None:
        super().__init__(Path(base_dir) if base_dir else DEFAULT_SNAPSHOT_DIR)
