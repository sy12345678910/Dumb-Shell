from __future__ import annotations

import asyncio
import subprocess
from typing import Any

from pydantic_ai import RunContext

from dumb_core.agent_factory import EngineDeps
from dumb_core.plugins._toolkit import system_tool


def _read_meminfo() -> dict[str, int]:
    info: dict[str, int] = {}
    with open("/proc/meminfo") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2:
                info[parts[0].rstrip(":")] = int(parts[1])
    return info


@system_tool()
async def get_cpu_usage(ctx: RunContext[EngineDeps]) -> dict[str, Any]:
    """Get the current CPU usage percentage of the system."""
    try:
        import psutil  # type: ignore[import-untyped]

        cpu = await asyncio.to_thread(psutil.cpu_percent, interval=0.5)
    except ImportError:

        def _read_stat() -> tuple[int, int]:
            with open("/proc/stat") as f:
                vals = [int(v) for v in f.readline().split()[1:]]
            return vals[3], sum(vals)  # idle, total

        idle1, total1 = await asyncio.to_thread(_read_stat)
        await asyncio.sleep(0.5)
        idle2, total2 = await asyncio.to_thread(_read_stat)
        diff_total = total2 - total1
        diff_idle = idle2 - idle1
        cpu = round((1 - diff_idle / diff_total) * 100, 1) if diff_total else 0.0

    return {"cpu_percent": cpu}


@system_tool()
async def get_memory_usage(ctx: RunContext[EngineDeps]) -> dict[str, Any]:
    """Get current RAM usage: total, used and available memory in GB."""
    try:
        import psutil  # type: ignore[import-untyped]

        mem = psutil.virtual_memory()
        return {
            "total_gb": round(mem.total / 1e9, 2),
            "used_gb": round(mem.used / 1e9, 2),
            "available_gb": round(mem.available / 1e9, 2),
            "used_percent": mem.percent,
        }
    except ImportError:
        info = await asyncio.to_thread(_read_meminfo)
        total = info.get("MemTotal", 0) * 1024
        available = info.get("MemAvailable", 0) * 1024
        used = total - available
        return {
            "total_gb": round(total / 1e9, 2),
            "used_gb": round(used / 1e9, 2),
            "available_gb": round(available / 1e9, 2),
            "used_percent": round(used / total * 100, 1) if total else 0.0,
        }


@system_tool()
async def list_processes(
    ctx: RunContext[EngineDeps], filter_name: str = ""
) -> list[dict[str, Any]]:
    """List running processes. Pass filter_name to search by process name.
    Returns pid, name, cpu_percent and memory_percent for each process."""
    try:
        import psutil  # type: ignore[import-untyped]

        procs: list[dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent", "status"]):
            try:
                info = proc.info
                if filter_name and filter_name.lower() not in (info.get("name") or "").lower():
                    continue
                procs.append(info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return procs
    except ImportError:
        raw = await asyncio.to_thread(subprocess.run, ["ps", "aux"], capture_output=True, text=True)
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
