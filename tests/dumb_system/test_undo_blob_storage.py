"""Tests for dumb_system.undo.blob_storage.UndoBlobStorage."""

from pathlib import Path

import pytest

from dumb_system.undo import UndoBlobStorage


def test_capture_and_restore_existing_file(tmp_path: Path) -> None:
    storage = UndoBlobStorage(tmp_path / "blobs")
    target = tmp_path / "notes.txt"
    target.write_text("original", encoding="utf-8")

    payload = storage.capture_file(str(target), "entry_1")
    assert payload["existed_before"] is True
    assert payload["blob_path"] is not None

    target.write_text("modified", encoding="utf-8")
    assert storage.restore_file(payload) is True
    assert target.read_text(encoding="utf-8") == "original"

    storage.delete_blob("entry_1")
    assert not (tmp_path / "blobs" / "entry_1").exists()


def test_capture_and_restore_missing_file_removes_created_file(tmp_path: Path) -> None:
    storage = UndoBlobStorage(tmp_path / "blobs")
    target = tmp_path / "new.txt"

    payload = storage.capture_file(str(target), "entry_2")
    assert payload["existed_before"] is False
    assert payload["blob_path"] is None

    target.write_text("created", encoding="utf-8")
    assert storage.restore_file(payload) is True
    assert not target.exists()


def test_capture_and_restore_directory(tmp_path: Path) -> None:
    storage = UndoBlobStorage(tmp_path / "blobs")
    folder = tmp_path / "dir"
    folder.mkdir()
    (folder / "a.txt").write_text("hello", encoding="utf-8")

    payload = storage.capture_file(str(folder), "entry_3")
    assert payload["is_dir"] is True

    (folder / "a.txt").unlink()
    folder.rmdir()
    assert storage.restore_file(payload) is True
    assert (folder / "a.txt").read_text(encoding="utf-8") == "hello"


def test_rejects_invalid_entry_id(tmp_path: Path) -> None:
    storage = UndoBlobStorage(tmp_path / "blobs")
    with pytest.raises(ValueError, match="Invalid undo entry id"):
        storage.delete_blob("../escape")
