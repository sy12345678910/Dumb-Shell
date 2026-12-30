"""Application launcher backend for the App Panel.

Scans freedesktop ``.desktop`` entries and launches apps by ``desktop_id``.
All filesystem work is synchronous and runs via ``asyncio.to_thread``.
"""

import asyncio
import logging
import os
import pwd
import re
import shlex
from pathlib import Path

from dumb_system.hardware import _proc
from dumb_system.wm.icons import resolve_icon_path
from shared.system_schemas import AppEntrySchema, AppsSnapshotSchema

logger = logging.getLogger(__name__)

_DESKTOP_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*\.desktop$")
_FIELD_CODE_RE = re.compile(r"%[fFuUick]")
_HIDDEN_VALUES = {"true", "1", "yes"}


def _data_dirs(env: str, default: str) -> list[Path]:
    return [Path(d) for d in os.environ.get(env, default).split(":") if d]


def _applications_dirs() -> list[Path]:
    """Same lookup order as dumb_system.wm.icons (user dir wins)."""
    data_home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    dirs = [Path(data_home) / "applications"]
    dirs += [d / "applications" for d in _data_dirs("XDG_DATA_DIRS", "/usr/local/share:/usr/share")]
    dirs += [
        Path.home() / ".local/share/flatpak/exports/share/applications",
        Path("/var/lib/flatpak/exports/share/applications"),
        Path("/var/lib/snapd/desktop/applications"),
    ]
    return dirs


def _profile_name() -> str:
    try:
        pw = pwd.getpwuid(os.getuid())
    except (KeyError, OSError):
        return os.environ.get("USER", "")
    full_name = pw.pw_gecos.split(",")[0].strip()
    return full_name or pw.pw_name


def _parse_desktop_entry(path: Path) -> dict[str, str]:
    """Parse the ``[Desktop Entry]`` section into a plain key->value dict."""
    entries: dict[str, str] = {}
    in_section = False
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("["):
                    in_section = line == "[Desktop Entry]"
                    continue
                if not in_section or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                if "[" in key:  # localized key like Name[uk]
                    continue
                entries.setdefault(key, value.strip())
    except OSError:
        logger.warning("Failed to read desktop file %s", path)
    return entries


def _iter_desktop_files() -> list[Path]:
    seen: set[str] = set()
    files: list[Path] = []
    for directory in _applications_dirs():
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.desktop")):
            if path.name in seen:
                continue
            seen.add(path.name)
            files.append(path)
    return files


def _is_hidden(entry: dict[str, str]) -> bool:
    return any(entry.get(key, "").lower() in _HIDDEN_VALUES for key in ("Hidden", "NoDisplay"))


def scan_apps() -> list[AppEntrySchema]:
    """Return all visible Application entries sorted by display name."""
    apps: list[AppEntrySchema] = []
    for path in _iter_desktop_files():
        entry = _parse_desktop_entry(path)
        if entry.get("Type", "Application") != "Application" or _is_hidden(entry):
            continue
        name = entry.get("Name", "").strip()
        if not name:
            continue
        apps.append(
            AppEntrySchema(
                desktop_id=path.name,
                name=name,
                icon=resolve_icon_path(path.name) or "",
            )
        )
    apps.sort(key=lambda app: app.name.casefold())
    return apps


def _find_desktop_file(desktop_id: str) -> Path | None:
    for directory in _applications_dirs():
        candidate = directory / desktop_id
        if candidate.is_file():
            return candidate
    return None


def _exec_to_argv(exec_line: str) -> list[str]:
    """Split an Exec line, dropping field codes (%u, %f, ...) per spec."""
    try:
        tokens = shlex.split(exec_line, posix=True)
    except ValueError:
        logger.warning("Failed to parse Exec line %r", exec_line)
        return []
    argv: list[str] = []
    for token in tokens:
        token = token.replace("%%", "\x00")
        token = _FIELD_CODE_RE.sub("", token).replace("\x00", "%")
        if token:
            argv.append(token)
    return argv


async def _resolve_launch_argv(desktop_id: str) -> list[str]:
    if not _DESKTOP_ID_RE.match(desktop_id):
        logger.warning("Rejected invalid desktop id %r", desktop_id)
        return []
    path = await asyncio.to_thread(_find_desktop_file, desktop_id)
    if path is None:
        logger.warning("Desktop file not found for %r", desktop_id)
        return []
    entry = await asyncio.to_thread(_parse_desktop_entry, path)
    argv = _exec_to_argv(entry.get("Exec", ""))
    if not argv:
        logger.warning("No usable Exec line in %s", path)
    return argv


async def launch_app(desktop_id: str) -> bool:
    """Launch the app identified by its ``*.desktop`` file name."""
    argv = await _resolve_launch_argv(desktop_id)
    if not argv:
        return False
    try:
        await _proc.spawn_detached(*argv)
    except OSError:
        logger.exception("Failed to launch %s", desktop_id)
        return False
    return True


class AppLauncher:
    """Controller exposed through SystemManager for the App Panel."""

    async def get_snapshot(self) -> AppsSnapshotSchema:
        apps = await asyncio.to_thread(scan_apps)
        return AppsSnapshotSchema(profile_name=await asyncio.to_thread(_profile_name), apps=apps)

    async def launch(self, desktop_id: str) -> bool:
        return await launch_app(desktop_id)
