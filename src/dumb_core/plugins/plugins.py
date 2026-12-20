from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path
from typing import Any

from aifunckit._internal.log_config import logger
from aifunckit.sdk import BasePlugin, describe


class LinuxSystemPlugin(BasePlugin):
    """Built-in AIE plugin for Linux system operations.

    Provides disk, memory, CPU, filesystem, process, and shell-command
    capabilities as first-class plugin actions. Defaults to safe (dry-run)
    mode for destructive operations.
    """

    plugin_name: str = "system"

    def __init__(self) -> None:
        super().__init__()
        self.plugin_name = "system"

    # ------------------------------------------------------------------ #
    # Disk / filesystem                                                    #
    # ------------------------------------------------------------------ #

    @describe(
        "Get disk usage statistics (total, used, free in GB and used percent) "
        "for a directory or mount point"
    )
    def get_disk_usage(self, path: str = "/") -> dict[str, Any]:
        """Return disk space info for path."""
        stat = shutil.disk_usage(path)
        result: dict[str, Any] = {
            "path": path,
            "total_gb": round(stat.total / 1e9, 2),
            "used_gb": round(stat.used / 1e9, 2),
            "free_gb": round(stat.free / 1e9, 2),
            "used_percent": round(stat.used / stat.total * 100, 1),
        }
        self.update_context("disk_usage", result)
        return result

    @describe(
        "List files and directories inside a path. "
        "Pass extension like '.log' to filter by file type."
    )
    def list_files(self, path: str = ".", extension: str = "") -> list[str]:
        """Return sorted file paths inside path, optionally filtered by extension."""
        p = Path(path).expanduser()
        if not p.exists():
            return []
        if extension:
            files = [str(f) for f in p.rglob(f"*{extension}") if f.is_file()]
        else:
            files = [str(f) for f in p.iterdir()]
        self.update_context("last_listed_path", path)
        return sorted(files)

    @describe(
        "Delete a file or directory. "
        "IMPORTANT: dry_run=True (default) only previews the deletion without removing anything. "
        "Set dry_run=False to actually delete.",
        is_acceptable_by_default=False
    )
    def delete_file(self, path: str, dry_run: bool = True) -> dict[str, Any]:
        """Safely delete a file or directory tree.

        dry_run=True (default) is a safety guard — it returns what WOULD be deleted
        without touching the filesystem. Pass dry_run=False to actually delete.
        """
        p = Path(path).expanduser()
        if not p.exists():
            return {"status": "not_found", "path": str(p), "deleted": False}
        if dry_run:
            size_bytes = (
                sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
                if p.is_dir()
                else p.stat().st_size
            )
            return {
                "status": "dry_run",
                "path": str(p),
                "deleted": False,
                "is_directory": p.is_dir(),
                "size_bytes": size_bytes,
                "message": "Re-run with dry_run=False to actually delete",
            }
        try:
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
            logger.info("Deleted path '%s'", p)
            return {"status": "deleted", "path": str(p), "deleted": True}
        except PermissionError as exc:
            logger.warning("Permission denied deleting '%s': %s", p, exc)
            return {
                "status": "permission_denied",
                "path": str(p),
                "deleted": False,
                "error": str(exc),
            }
        except OSError as exc:
            logger.error("Failed to delete '%s': %s", p, exc, exc_info=True)
            return {
                "status": "error",
                "path": str(p),
                "deleted": False,
                "error": str(exc),
            }

    @describe(
        "Find files matching a glob pattern recursively under a directory. "
        "Example: path='/var/log', pattern='*.log'"
    )
    def find_files(self, path: str, pattern: str = "*") -> list[str]:
        """Return all files matching pattern under path."""
        p = Path(path).expanduser()
        if not p.exists():
            return []
        return sorted(str(f) for f in p.rglob(pattern) if f.is_file())

    # ------------------------------------------------------------------ #
    # Shell commands                                                       #
    # ------------------------------------------------------------------ #

    @describe(
        "Run a shell command and return its stdout, stderr and exit code. "
        "timeout sets maximum seconds to wait (default 30).",
        is_acceptable_by_default=False
    )
    async def run_shell_command(
        self, command: str, timeout: float = 30.0
    ) -> dict[str, Any]:
        """Execute a shell command asynchronously with a timeout guard."""
        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
            result: dict[str, Any] = {
                "command": command,
                "exit_code": proc.returncode,
                "stdout": stdout.decode("utf-8", errors="replace").strip(),
                "stderr": stderr.decode("utf-8", errors="replace").strip(),
                "timed_out": False,
            }
        except asyncio.TimeoutError:
            logger.warning("Shell command timed out after %.1fs: %s", timeout, command)
            result = {
                "command": command,
                "exit_code": -1,
                "stdout": "",
                "stderr": f"Command timed out after {timeout}s",
                "timed_out": True,
            }
        except Exception as exc:
            logger.error("Shell command '%s' failed: %s", command, exc, exc_info=True)
            result = {
                "command": command,
                "exit_code": -1,
                "stdout": "",
                "stderr": str(exc),
                "timed_out": False,
            }
        self.update_context("last_command", result)
        return result

    # ------------------------------------------------------------------ #
    # CPU / Memory                                                         #
    # ------------------------------------------------------------------ #

    @describe("Get the current CPU usage percentage of the system")
    def get_cpu_usage(self) -> dict[str, Any]:
        """Return CPU usage percent. Uses psutil if available, /proc/stat otherwise."""
        try:
            import psutil  # type: ignore[import-untyped]
            cpu = psutil.cpu_percent(interval=0.5)
        except ImportError:
            # Fallback: two-sample read of /proc/stat
            def _read_stat() -> tuple[int, int]:
                with open("/proc/stat") as f:
                    vals = [int(v) for v in f.readline().split()[1:]]
                return vals[3], sum(vals)  # idle, total

            idle1, total1 = _read_stat()
            import time; time.sleep(0.5)
            idle2, total2 = _read_stat()
            diff_total = total2 - total1
            diff_idle = idle2 - idle1
            cpu = round((1 - diff_idle / diff_total) * 100, 1) if diff_total else 0.0

        result: dict[str, Any] = {"cpu_percent": cpu}
        self.update_context("cpu_usage", result)
        return result

    @describe("Get current RAM usage: total, used and available memory in GB")
    def get_memory_usage(self) -> dict[str, Any]:
        """Return RAM stats. Uses psutil if available, /proc/meminfo otherwise."""
        try:
            import psutil  # type: ignore[import-untyped]
            mem = psutil.virtual_memory()
            result: dict[str, Any] = {
                "total_gb": round(mem.total / 1e9, 2),
                "used_gb": round(mem.used / 1e9, 2),
                "available_gb": round(mem.available / 1e9, 2),
                "used_percent": mem.percent,
            }
        except ImportError:
            info: dict[str, int] = {}
            with open("/proc/meminfo") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2:
                        info[parts[0].rstrip(":")] = int(parts[1])
            total = info.get("MemTotal", 0) * 1024
            available = info.get("MemAvailable", 0) * 1024
            used = total - available
            result = {
                "total_gb": round(total / 1e9, 2),
                "used_gb": round(used / 1e9, 2),
                "available_gb": round(available / 1e9, 2),
                "used_percent": round(used / total * 100, 1) if total else 0.0,
            }
        self.update_context("memory_usage", result)
        return result

    # ------------------------------------------------------------------ #
    # Processes                                                            #
    # ------------------------------------------------------------------ #

    @describe(
        "List running processes. Pass filter_name to search by process name. "
        "Returns pid, name, cpu_percent and memory_percent for each process."
    )
    def list_processes(self, filter_name: str = "") -> list[dict[str, Any]]:
        """Return running processes, optionally filtered by name substring."""
        try:
            import psutil  # type: ignore[import-untyped]
            procs: list[dict[str, Any]] = []
            for proc in psutil.process_iter(
                ["pid", "name", "cpu_percent", "memory_percent", "status"]
            ):
                try:
                    info = proc.info
                    if filter_name and filter_name.lower() not in (
                        info.get("name") or ""
                    ).lower():
                        continue
                    procs.append(info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            return procs
        except ImportError:
            raw = subprocess.run(["ps", "aux"], capture_output=True, text=True)
            procs = []
            for line in raw.stdout.strip().split("\n")[1:]:
                parts = line.split(None, 10)
                if len(parts) < 11:
                    continue
                name = parts[10]
                if filter_name and filter_name.lower() not in name.lower():
                    continue
                try:
                    procs.append(
                        {
                            "pid": int(parts[1]),
                            "name": name,
                            "cpu_percent": float(parts[2]),
                            "memory_percent": float(parts[3]),
                            "status": parts[7],
                        }
                    )
                except (ValueError, IndexError):
                    continue
            return procs

    @describe(
        "Kill a running process by its PID. "
        "Use force=True to send SIGKILL (immediate), "
        "force=False (default) sends SIGTERM (graceful shutdown).",
        is_acceptable_by_default=False
    )
    async def kill_process(
        self, pid: int, force: bool = False
    ) -> dict[str, Any]:
        """Send SIGTERM (graceful) or SIGKILL (force) to a process."""
        signal_flag = "-9" if force else "-15"
        result = await self.run_shell_command(f"kill {signal_flag} {pid}", timeout=10.0)
        return {
            "pid": pid,
            "signal": "SIGKILL" if force else "SIGTERM",
            "exit_code": result["exit_code"],
            "stderr": result.get("stderr", ""),
        }

    # ------------------------------------------------------------------ #
    # systemd / services                                                   #
    # ------------------------------------------------------------------ #

    @describe(
        "Get the status of a systemd service (active/inactive/failed). "
        "Example: service_name='nginx'"
    )
    async def get_service_status(self, service_name: str) -> dict[str, Any]:
        """Return the systemd status of a named service."""
        result = await self.run_shell_command(
            f"systemctl is-active {service_name}", timeout=10.0
        )
        status = result["stdout"].strip()
        return {
            "service": service_name,
            "status": status,
            "is_active": status == "active",
        }

    @describe(
        "Restart a systemd service. "
        "Example: service_name='nginx'. Requires sudo privileges.",
        is_acceptable_by_default=False
    )
    async def restart_service(self, service_name: str) -> dict[str, Any]:
        """Restart a systemd service with systemctl restart."""
        result = await self.run_shell_command(
            f"systemctl restart {service_name}", timeout=30.0
        )
        return {
            "service": service_name,
            "restarted": result["exit_code"] == 0,
            "exit_code": result["exit_code"],
            "stderr": result.get("stderr", ""),
        }

