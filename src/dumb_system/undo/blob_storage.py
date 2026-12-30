"""File snapshot storage for agent undo operations."""

import logging
import os
import re
import shutil
from pathlib import Path

from shared.dynamic_types import JsonObject

logger = logging.getLogger(__name__)

_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
DEFAULT_UNDO_DIR = (
    Path(os.environ.get("XDG_DATA_HOME", "~/.local/share")).expanduser()
    / "dumb_shell"
    / "undo_blobs"
)


def _remove_path(target: Path) -> None:
    if target.is_dir() and not target.is_symlink():
        shutil.rmtree(target)
    elif target.exists() or target.is_symlink():
        target.unlink()


class UndoBlobStorage:
    """Stores pre-action file backups under `<root>/<entry_id>/backup`."""

    def __init__(self, root: str | os.PathLike[str] | None = None) -> None:
        self._root = Path(root).expanduser() if root else DEFAULT_UNDO_DIR

    def _entry_dir(self, entry_id: str) -> Path:
        if not _ID_RE.match(entry_id):
            raise ValueError(f"Invalid undo entry id: {entry_id!r}")
        return self._root / entry_id

    def capture_file(self, path: str, entry_id: str) -> JsonObject:
        """Back up `path` before mutation, or record that it did not exist."""
        target = Path(path).expanduser()
        entry_dir = self._entry_dir(entry_id)
        if not target.exists() and not target.is_symlink():
            return {
                "kind": "file",
                "path": str(target),
                "existed_before": False,
                "is_dir": False,
                "blob_path": None,
            }
        entry_dir.mkdir(parents=True, exist_ok=True)
        backup = entry_dir / "backup"
        if backup.exists() or backup.is_symlink():
            _remove_path(backup)
        is_dir = target.is_dir() and not target.is_symlink()
        if is_dir:
            shutil.copytree(target, backup, symlinks=True)
        else:
            shutil.copy2(target, backup, follow_symlinks=False)
        return {
            "kind": "file",
            "path": str(target),
            "existed_before": True,
            "is_dir": is_dir,
            "blob_path": str(backup),
        }

    def restore_file(self, restore_payload: JsonObject) -> bool:
        """Restore a file from backup or delete a newly created file."""
        raw_path = restore_payload.get("path")
        if not isinstance(raw_path, str) or not raw_path:
            return False
        target = Path(raw_path).expanduser()
        existed_before = bool(restore_payload.get("existed_before"))
        try:
            if not existed_before:
                _remove_path(target)
                return True
            return self._copy_backup_to_target(restore_payload.get("blob_path"), target)
        except OSError:
            logger.exception("Failed to restore file snapshot for %s", target)
            return False

    def _copy_backup_to_target(self, blob_path: object, target: Path) -> bool:
        if not isinstance(blob_path, str) or not blob_path:
            return False
        backup = Path(blob_path)
        if not backup.exists() and not backup.is_symlink():
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        _remove_path(target)
        if backup.is_dir() and not backup.is_symlink():
            shutil.copytree(backup, target, symlinks=True)
        else:
            shutil.copy2(backup, target, follow_symlinks=False)
        return True

    def delete_blob(self, entry_id: str) -> None:
        """Remove the backup directory for `entry_id` if present."""
        entry_dir = self._entry_dir(entry_id)
        if entry_dir.exists():
            shutil.rmtree(entry_dir, ignore_errors=True)
