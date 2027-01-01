"""File snapshot storage for agent undo operations.

A snapshot is `<root>/<entry_id>/`: `meta.json`, `backup` (the path itself) and, when
the path is a symlink, `target` (the file behind it). Restore takes only the entry id
and reads every path from `meta.json`, so a caller cannot choose what gets overwritten
or deleted.
"""

import logging
import os
import re
import shutil
import stat
import threading
import uuid
from pathlib import Path

from pydantic import BaseModel, ConfigDict, field_validator

logger = logging.getLogger(__name__)

_ID_RE = re.compile(r"[A-Za-z0-9_-]+")
_META = "meta.json"
_BACKUP = "backup"
_TARGET = "target"
DEFAULT_UNDO_DIR = (
    Path(os.environ.get("XDG_DATA_HOME", "~/.local/share")).expanduser()
    / "dumb_shell"
    / "undo_blobs"
)


class _SavedPath(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    path: str
    existed_before: bool
    """No default: a missing value must never be read as "delete what is there"."""

    @field_validator("path")
    @classmethod
    def _require_absolute(cls, value: str) -> str:
        if not os.path.isabs(value):
            raise ValueError(f"Snapshot path is not absolute: {value!r}")
        return value


class _SnapshotMeta(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    source: _SavedPath
    link_target: _SavedPath | None = None


def _exists(path: Path) -> bool:
    """Whether anything, a dangling link included, is at `path`.

    Unlike `os.path.lexists`, an unreadable path raises instead of counting as missing.
    """
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def _is_folder(path: Path) -> bool:
    return path.is_dir() and not path.is_symlink()


def _remove_path(path: Path) -> None:
    if _is_folder(path):
        shutil.rmtree(path)
    elif _exists(path):
        path.unlink()


def _copy(source: Path, destination: Path) -> None:
    """Copy a file, folder or link (as a link) to a path that does not exist yet."""
    if _is_folder(source):
        shutil.copytree(source, destination, symlinks=True)
    else:
        shutil.copy2(source, destination, follow_symlinks=False)


def _make_writable(root: Path) -> None:
    """Copies keep the permissions of read-only folders, which would block deleting them."""
    for folder, _subfolders, _files in os.walk(root):
        try:
            os.chmod(folder, os.stat(folder).st_mode | stat.S_IWUSR)
        except OSError:
            logger.debug("Cannot make %s writable", folder, exc_info=True)


def _discard(path: Path) -> None:
    """Delete a copy that is no longer needed; a leftover is logged, not an error."""
    try:
        if _is_folder(path):
            _make_writable(path)
        _remove_path(path)
    except OSError:
        logger.warning("Could not delete %s", path, exc_info=True)


def _sibling(path: Path) -> Path:
    """An unused hidden name next to `path`, so `os.replace` stays on one filesystem."""
    return path.with_name(f".dumbshell-undo-{uuid.uuid4().hex}")


def _replace_folder(staged: Path, target: Path) -> None:
    """`os.replace` cannot overwrite a folder, so the old version is renamed away first."""
    old = _sibling(target)
    os.replace(target, old)
    try:
        os.replace(staged, target)
    except OSError:
        os.replace(old, target)
        raise
    _discard(old)


def _swap_in(backup: Path, target: Path) -> None:
    """Replace `target` with a copy of `backup`, keeping the old version until that works."""
    staged = _sibling(target)
    try:
        _copy(backup, staged)
        if _exists(target) and (_is_folder(target) or _is_folder(staged)):
            _replace_folder(staged, target)
        else:
            os.replace(staged, target)
    finally:
        _discard(staged)


def _save(path: Path, backup: Path) -> _SavedPath:
    """Copy whatever is at `path` to `backup` and describe it for the metadata."""
    existed = _exists(path)
    if existed:
        _copy(path, backup)
    return _SavedPath(path=str(path), existed_before=existed)


def _write_snapshot(source: Path, entry_dir: Path) -> None:
    """Fill a new entry folder; `meta.json` comes last, so a partial one cannot restore."""
    entry_dir.mkdir(parents=True)
    try:
        link_target = None
        if source.is_symlink():
            resolved = Path(os.path.realpath(source))
            # Writing through a link only ever changes a file, never a folder or device.
            if resolved.is_file() or not _exists(resolved):
                link_target = _save(resolved, entry_dir / _TARGET)
        meta = _SnapshotMeta(source=_save(source, entry_dir / _BACKUP), link_target=link_target)
        (entry_dir / _META).write_text(meta.model_dump_json(), encoding="utf-8")
    except BaseException:
        _discard(entry_dir)
        raise


def _is_same_link(path: Path, saved: Path) -> bool:
    return path.is_symlink() and os.readlink(path) == os.readlink(saved)


def _restore_path(saved: _SavedPath, backup: Path) -> None:
    path = Path(saved.path)
    if not saved.existed_before:
        _remove_path(path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    _swap_in(backup, path)


def _restore_snapshot(entry_dir: Path) -> None:
    meta = _SnapshotMeta.model_validate_json((entry_dir / _META).read_bytes())
    target = meta.link_target
    # Only an intact link can have been written through. If the action removed or replaced
    # the link, the file behind it is put back only when it is gone too: it may hold later
    # edits that the undo must not overwrite.
    if target is not None and (
        _is_same_link(Path(meta.source.path), entry_dir / _BACKUP) or not _exists(Path(target.path))
    ):
        _restore_path(target, entry_dir / _TARGET)
    _restore_path(meta.source, entry_dir / _BACKUP)


class UndoBlobStorage:
    """Stores pre-action snapshots under `<root>/<entry_id>/`."""

    def __init__(self, root: str | os.PathLike[str] | None = None) -> None:
        self._root = Path(root).expanduser() if root else DEFAULT_UNDO_DIR
        # Calls arrive in worker threads; two restores of one path would trip over each other.
        self._lock = threading.Lock()

    def _entry_dir(self, entry_id: str) -> Path:
        if not _ID_RE.fullmatch(entry_id):
            raise ValueError(f"Invalid undo entry id: {entry_id!r}")
        return self._root / entry_id

    def capture_file(self, path: str, entry_id: str) -> bool:
        """Back up `path` before mutation, or record that it did not exist.

        A symlink is saved together with the file it points to, because writing
        through the link changes that file.
        """
        try:
            _write_snapshot(Path(path).expanduser(), self._entry_dir(entry_id))
        except (OSError, ValueError):
            logger.exception("Failed to capture an undo snapshot of %r", path)
            return False
        return True

    def restore_file(self, entry_id: str) -> bool:
        """Put back what `capture_file` saved for `entry_id`."""
        try:
            with self._lock:
                _restore_snapshot(self._entry_dir(entry_id))
        except (OSError, ValueError):
            logger.exception("Failed to restore undo entry %r", entry_id)
            return False
        return True

    def delete_blob(self, entry_id: str) -> None:
        """Remove the snapshot for `entry_id` if present."""
        entry_dir = self._entry_dir(entry_id)
        with self._lock:
            _discard(entry_dir)
