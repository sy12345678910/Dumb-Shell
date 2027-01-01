"""Tests for dumb_system.undo.blob_storage.UndoBlobStorage."""

import json
import os
import shutil
from pathlib import Path

import pytest

from dumb_system.undo import UndoBlobStorage


@pytest.fixture
def storage(tmp_path: Path) -> UndoBlobStorage:
    return UndoBlobStorage(tmp_path / "blobs")


@pytest.fixture
def work(tmp_path: Path) -> Path:
    folder = tmp_path / "work"
    folder.mkdir()
    return folder


def _names(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.iterdir())


def test_capture_and_restore_existing_file(storage, work: Path, tmp_path: Path) -> None:
    target = work / "notes.txt"
    target.write_text("original")

    assert storage.capture_file(str(target), "entry_1") is True
    target.write_text("modified")

    assert storage.restore_file("entry_1") is True
    assert target.read_text() == "original"
    assert _names(work) == ["notes.txt"]

    storage.delete_blob("entry_1")
    assert not (tmp_path / "blobs" / "entry_1").exists()
    assert storage.restore_file("entry_1") is False


def test_restore_removes_a_file_that_did_not_exist(storage, work: Path) -> None:
    target = work / "new.txt"

    assert storage.capture_file(str(target), "entry") is True
    target.write_text("created")

    assert storage.restore_file("entry") is True
    assert not target.exists()


def test_capture_and_restore_directory(storage, work: Path) -> None:
    folder = work / "dir"
    folder.mkdir()
    (folder / "a.txt").write_text("hello")

    assert storage.capture_file(str(folder), "entry") is True
    (folder / "a.txt").write_text("changed")
    (folder / "added.txt").write_text("added later")

    assert storage.restore_file("entry") is True
    assert _names(folder) == ["a.txt"]
    assert (folder / "a.txt").read_text() == "hello"
    assert _names(work) == ["dir"]


def test_restore_replaces_a_folder_with_the_saved_file(storage, work: Path) -> None:
    target = work / "thing"
    target.write_text("file")
    storage.capture_file(str(target), "entry")
    target.unlink()
    target.mkdir()
    (target / "inside").write_text("x")

    assert storage.restore_file("entry") is True
    assert target.read_text() == "file"
    assert _names(work) == ["thing"]


def test_rejects_invalid_entry_id(storage, work: Path) -> None:
    (work / "a").write_text("x")

    assert storage.capture_file(str(work / "a"), "../escape") is False
    assert storage.restore_file("../escape") is False
    assert storage.restore_file("entry\n") is False
    with pytest.raises(ValueError, match="Invalid undo entry id"):
        storage.delete_blob("../escape")


@pytest.mark.parametrize(
    "tamper",
    [
        lambda meta: meta["source"].pop("existed_before"),
        lambda meta: meta["source"].update(existed_before=None),
        lambda meta: meta["source"].update(existed_before="false"),
        lambda meta: meta["source"].update(path="relative.txt"),
        lambda meta: meta.update(extra=1),
        lambda meta: meta.pop("source"),
    ],
    ids=["no existed_before", "null", "string", "relative path", "unknown key", "no source"],
)
def test_restore_rejects_invalid_metadata(storage, work: Path, tmp_path: Path, tamper) -> None:
    target = work / "keep.txt"
    target.write_text("original")
    storage.capture_file(str(target), "entry")
    target.write_text("current")
    meta_path = tmp_path / "blobs" / "entry" / "meta.json"
    meta = json.loads(meta_path.read_text())
    tamper(meta)
    meta_path.write_text(json.dumps(meta))

    assert storage.restore_file("entry") is False
    assert target.read_text() == "current"


def test_restore_without_metadata_or_backup_keeps_the_target(
    storage, work: Path, tmp_path: Path
) -> None:
    target = work / "keep.txt"
    target.write_text("original")
    storage.capture_file(str(target), "no_meta")
    storage.capture_file(str(target), "no_backup")
    (tmp_path / "blobs" / "no_meta" / "meta.json").unlink()
    (tmp_path / "blobs" / "no_backup" / "backup").unlink()
    target.write_text("current")

    assert storage.restore_file("no_meta") is False
    assert storage.restore_file("no_backup") is False
    assert target.read_text() == "current"


def test_capture_does_not_overwrite_an_existing_snapshot(storage, work: Path) -> None:
    target = work / "a.txt"
    target.write_text("first")
    storage.capture_file(str(target), "entry")
    target.write_text("second")

    assert storage.capture_file(str(target), "entry") is False
    assert storage.restore_file("entry") is True
    assert target.read_text() == "first"


def test_failed_capture_leaves_no_snapshot(
    storage, work: Path, tmp_path: Path, monkeypatch
) -> None:
    os.mkfifo(work / "pipe")
    monkeypatch.chdir(work)
    (work / "relative.txt").write_text("x")

    assert storage.capture_file(str(work / "pipe"), "fifo") is False
    assert storage.capture_file("relative.txt", "relative") is False
    assert _names(tmp_path / "blobs") == []


def test_failed_copy_keeps_the_old_file(storage, work: Path, monkeypatch) -> None:
    target = work / "a.txt"
    target.write_text("original")
    storage.capture_file(str(target), "entry")
    target.write_text("current")

    def half_copy(source, destination, **kwargs) -> None:
        Path(destination).write_text("orig")
        raise OSError("disk full")

    monkeypatch.setattr(shutil, "copy2", half_copy)

    assert storage.restore_file("entry") is False
    assert target.read_text() == "current"
    assert _names(work) == ["a.txt"]


def test_failed_swap_keeps_the_old_folder(storage, work: Path, monkeypatch) -> None:
    folder = work / "dir"
    folder.mkdir()
    (folder / "a.txt").write_text("original")
    storage.capture_file(str(folder), "entry")
    (folder / "a.txt").write_text("current")
    real_replace = os.replace
    calls: list[str] = []

    def replace(source, destination) -> None:
        calls.append(str(destination))
        if len(calls) == 2:  # the staged copy moving into place
            raise OSError("swap failed")
        real_replace(source, destination)

    monkeypatch.setattr(os, "replace", replace)

    assert storage.restore_file("entry") is False
    assert (folder / "a.txt").read_text() == "current"
    assert _names(work) == ["dir"]


def _linked_file(work: Path) -> tuple[Path, Path]:
    real = work / "real.txt"
    real.write_text("original")
    link = work / "link.txt"
    link.symlink_to("real.txt")
    return link, real


def test_restore_undoes_a_write_through_a_symlink(storage, work: Path) -> None:
    link, real = _linked_file(work)
    storage.capture_file(str(link), "entry")
    link.write_text("written through")

    assert storage.restore_file("entry") is True
    assert real.read_text() == "original"
    assert os.readlink(link) == "real.txt"
    assert _names(work) == ["link.txt", "real.txt"]


def test_restore_of_a_deleted_symlink_keeps_later_target_edits(storage, work: Path) -> None:
    link, real = _linked_file(work)
    storage.capture_file(str(link), "entry")
    link.unlink()
    real.write_text("edited afterwards")

    assert storage.restore_file("entry") is True
    assert os.readlink(link) == "real.txt"
    assert real.read_text() == "edited afterwards"


def test_restore_brings_back_a_deleted_symlink_and_target(storage, work: Path) -> None:
    link, real = _linked_file(work)
    storage.capture_file(str(link), "entry")
    link.unlink()
    real.unlink()

    assert storage.restore_file("entry") is True
    assert os.readlink(link) == "real.txt"
    assert real.read_text() == "original"


def test_restore_removes_a_file_created_through_a_dangling_symlink(storage, work: Path) -> None:
    link = work / "link"
    link.symlink_to(work / "missing" / "real.txt")
    (work / "missing").mkdir()
    storage.capture_file(str(link), "entry")
    link.write_text("created through the link")

    assert storage.restore_file("entry") is True
    assert link.is_symlink()
    assert not (work / "missing" / "real.txt").exists()


def test_a_symlink_to_a_folder_saves_only_the_link(storage, work: Path, tmp_path: Path) -> None:
    (work / "folder").mkdir()
    (work / "folder" / "a").write_text("x")
    link = work / "link"
    link.symlink_to("folder")

    assert storage.capture_file(str(link), "entry") is True
    assert _names(tmp_path / "blobs" / "entry") == ["backup", "meta.json"]
    link.unlink()

    assert storage.restore_file("entry") is True
    assert os.readlink(link) == "folder"


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory permissions")
def test_read_only_folders_do_not_block_restore_or_delete(
    storage, work: Path, tmp_path: Path
) -> None:
    folder = work / "dir"
    (folder / "locked").mkdir(parents=True)
    (folder / "locked" / "a").write_text("x")
    (folder / "locked").chmod(0o500)
    folder.chmod(0o500)

    try:
        assert storage.capture_file(str(folder), "entry") is True
        assert storage.restore_file("entry") is True
        assert (folder / "locked" / "a").read_text() == "x"
        assert _names(work) == ["dir"]

        storage.delete_blob("entry")
        assert not (tmp_path / "blobs" / "entry").exists()
    finally:
        for path in tmp_path.rglob("*"):
            if path.is_dir():
                path.chmod(0o700)
