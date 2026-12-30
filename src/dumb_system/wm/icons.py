"""Resolve an application id to an absolute icon image file path.

Looks up the app's ``.desktop`` file for its ``Icon=`` key, then searches
the icon theme directories (hicolor, user themes, Flatpak/Snap exports)
for the named icon. Icon files are indexed once per process; desktop-file
lookups and per-app results are cached.
"""

import os
import re
from pathlib import Path

_ICON_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
_IMAGE_EXTS = (".svg", ".png", ".svgz", ".xpm")
_EXT_PRIORITY = {".svg": 0, ".svgz": 1, ".png": 2, ".xpm": 3}
_MAX_ICON_DEPTH = 6

_app_cache: dict[str, str | None] = {}
_icon_index: dict[str, str] | None = None


def _data_dirs(env: str, default: str) -> list[Path]:
    return [Path(d) for d in os.environ.get(env, default).split(":") if d]


def _applications_dirs() -> list[Path]:
    data_home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    dirs = [Path(data_home) / "applications"]
    dirs += [d / "applications" for d in _data_dirs("XDG_DATA_DIRS", "/usr/local/share:/usr/share")]
    dirs += [
        Path.home() / ".local/share/flatpak/exports/share/applications",
        Path("/var/lib/flatpak/exports/share/applications"),
        Path("/var/lib/snapd/desktop/applications"),
    ]
    return dirs


def _icon_theme_dirs() -> list[Path]:
    data_home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    dirs = [Path.home() / ".icons", Path.home() / ".local/share/icons", Path(data_home) / "icons"]
    dirs += [d / "icons" for d in _data_dirs("XDG_DATA_DIRS", "/usr/local/share:/usr/share")]
    dirs += [
        Path.home() / ".local/share/flatpak/exports/share/icons",
        Path("/var/lib/flatpak/exports/share/icons"),
    ]
    return dirs


def _desktop_stems(app_id: str) -> list[str]:
    base = app_id[: -len(".desktop")] if app_id.endswith(".desktop") else app_id
    stems = [base]
    if base.lower() != base:
        stems.append(base.lower())
    return stems


def _parse_icon_key(desktop_file: Path) -> str | None:
    try:
        with desktop_file.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith("Icon="):
                    value = line.split("=", 1)[1].strip()
                    return value or None
    except OSError:
        return None
    return None


def _desktop_icon_ref(app_id: str) -> str | None:
    """Return the raw ``Icon=`` value from the app's .desktop file, if any."""
    for directory in _applications_dirs():
        if not directory.is_dir():
            continue
        for stem in _desktop_stems(app_id):
            for candidate in (directory / f"{stem}.desktop", directory / stem):
                if candidate.is_file():
                    ref = _parse_icon_key(candidate)
                    if ref:
                        return ref
    return None


def _build_icon_index() -> dict[str, str]:
    """Map icon name -> best file path across all icon theme directories."""
    index: dict[str, tuple[int, str]] = {}
    for base in _icon_theme_dirs():
        if not base.is_dir():
            continue
        for root, dirs, files in os.walk(base):
            depth = len(Path(root).relative_to(base).parts)
            if depth >= _MAX_ICON_DEPTH:
                dirs[:] = []
            for filename in files:
                stem, ext = os.path.splitext(filename)
                if ext not in _IMAGE_EXTS or not _ICON_NAME_RE.match(stem):
                    continue
                priority = _EXT_PRIORITY.get(ext, 99)
                current = index.get(stem)
                if current is None or priority < current[0]:
                    index[stem] = (priority, str(Path(root) / filename))
    return {name: path for name, (_prio, path) in index.items()}


def _get_icon_index() -> dict[str, str]:
    global _icon_index
    if _icon_index is None:
        _icon_index = _build_icon_index()
    return _icon_index


def _find_theme_icon(name: str) -> str | None:
    if not _ICON_NAME_RE.match(name):
        return None
    return _get_icon_index().get(name)


def _resolve_uncached(app_id: str) -> str | None:
    ref = _desktop_icon_ref(app_id)
    if ref:
        if os.path.isabs(ref):
            if Path(ref).is_file():
                return ref
        else:
            found = _find_theme_icon(ref)
            if found is not None:
                return found
    base = app_id[: -len(".desktop")] if app_id.endswith(".desktop") else app_id
    return _find_theme_icon(base)


def resolve_icon_path(app_id: str) -> str | None:
    """Return an absolute icon file path for `app_id`, or None if unknown."""
    app_id = app_id.strip()
    if not app_id:
        return None
    if app_id not in _app_cache:
        _app_cache[app_id] = _resolve_uncached(app_id)
    return _app_cache[app_id]


def clear_icon_cache() -> None:
    """Drop cached lookups (used by tests and after icon theme changes)."""
    _app_cache.clear()
    global _icon_index
    _icon_index = None
