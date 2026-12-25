from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from pydantic_ai import RunContext

from dumb_core.agent_factory import EngineDeps
from dumb_core.plugins._toolkit import (
    MAX_SEARCH_RESULTS,
    bounded_file_walk,
    system_tool,
)


@system_tool()
async def get_disk_usage(ctx: RunContext[EngineDeps], path: str = "/") -> dict[str, Any]:
    """Get disk usage statistics (total, used, free in GB and used percent)
    for a directory or mount point."""
    stat = shutil.disk_usage(path)
    return {
        "path": path,
        "total_gb": round(stat.total / 1e9, 2),
        "used_gb": round(stat.used / 1e9, 2),
        "free_gb": round(stat.free / 1e9, 2),
        "used_percent": round(stat.used / stat.total * 100, 1),
    }


@system_tool()
async def list_files(
    ctx: RunContext[EngineDeps], path: str = ".", extension: str = ""
) -> list[str]:
    """List files and directories inside a path.
    Pass extension like '.log' to filter by file type.
    Recursive listing is capped at 500 entries."""
    p = Path(path).expanduser()
    if not p.exists():
        return []
    if extension:
        files = [str(f) for f in bounded_file_walk(p, f"*{extension}") if f.is_file()]
    else:
        files = []
        for entry in p.iterdir():
            files.append(str(entry))
            if len(files) >= MAX_SEARCH_RESULTS:
                break
    return sorted(files)


@system_tool(approval=True)
async def delete_file(
    ctx: RunContext[EngineDeps], path: str, dry_run: bool = True
) -> dict[str, Any]:
    """Delete a file or directory.
    IMPORTANT: dry_run=True (default) only previews the deletion without removing anything.
    Set dry_run=False to actually delete."""
    p = Path(path).expanduser()
    if not p.exists():
        return {"status": "not_found", "path": str(p), "deleted": False}
    if dry_run:
        size_bytes = 0
        scanned = 0
        if p.is_dir():
            for f in bounded_file_walk(p, "*"):
                try:
                    if f.is_file():
                        size_bytes += f.stat().st_size
                        scanned += 1
                except OSError:
                    continue
        else:
            size_bytes = p.stat().st_size
            scanned = 1
        result: dict[str, Any] = {
            "status": "dry_run",
            "path": str(p),
            "deleted": False,
            "is_directory": p.is_dir(),
            "size_bytes": size_bytes,
            "message": "Re-run with dry_run=False to actually delete",
        }
        if scanned >= MAX_SEARCH_RESULTS:
            result["truncated"] = True
            result["message"] += " (size estimate truncated after 500 files)"
        return result
    try:
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()
        return {"status": "deleted", "path": str(p), "deleted": True}
    except PermissionError as exc:
        return {
            "status": "permission_denied",
            "path": str(p),
            "deleted": False,
            "error": str(exc),
        }
    except OSError as exc:
        return {
            "status": "error",
            "path": str(p),
            "deleted": False,
            "error": str(exc),
        }


@system_tool()
async def find_files(
    ctx: RunContext[EngineDeps], path: str, pattern: str = "*"
) -> list[str]:
    """Find files matching a glob pattern recursively under a directory.
    Example: path='/var/log', pattern='*.log'.
    Search is capped at 500 results and depth 10."""
    p = Path(path).expanduser()
    if not p.exists():
        return []
    return sorted(str(f) for f in bounded_file_walk(p, pattern) if f.is_file())
