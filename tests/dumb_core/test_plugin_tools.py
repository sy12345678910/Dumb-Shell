import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dumb_core.agent_factory import ApprovalResult, EngineDeps
from dumb_core.plugins import (
    _wm_client,
    disk_tools,
    process_tools,
    shell_tools,
    system_info_tools,
    systemd_tools,
    wm,
)
from dumb_core.plugins._toolkit import bounded_file_walk, exec_capture, system_tool
from shared.wm_schemas import WindowSchema, WorkspaceSchema


def _ctx(
    approval=None,
    progress=None,
    session_id: str = "sess-1",
) -> SimpleNamespace:
    deps = EngineDeps(
        session_id=session_id,
        approval_callback=approval,
        progress=progress,
    )
    return SimpleNamespace(deps=deps)


# --- _toolkit.bounded_file_walk -------------------------------------------


def test_bounded_file_walk_matches_pattern(tmp_path: Path):
    (tmp_path / "a.log").write_text("x")
    (tmp_path / "b.txt").write_text("x")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "c.log").write_text("x")

    found = sorted(p.name for p in bounded_file_walk(tmp_path, "*.log"))
    assert found == ["a.log", "c.log"]


def test_bounded_file_walk_respects_max_results(tmp_path: Path):
    for i in range(10):
        (tmp_path / f"f{i}.txt").write_text("x")
    found = list(bounded_file_walk(tmp_path, "*", max_results=3))
    assert len(found) == 3


def test_bounded_file_walk_respects_max_depth(tmp_path: Path):
    deep = tmp_path / "a" / "b" / "c"
    deep.mkdir(parents=True)
    (deep / "leaf.txt").write_text("x")
    (tmp_path / "top.txt").write_text("x")

    found = [p.name for p in bounded_file_walk(tmp_path, "*", max_depth=2)]
    assert "top.txt" in found
    assert "leaf.txt" not in found


# --- system_tool decorator -------------------------------------------------


async def _plain_tool(ctx, value: int = 1):
    """Do a thing. More detail here."""
    return {"value": value}


async def _failing_tool(ctx):
    """Fail."""
    raise RuntimeError("boom")


async def _pw_tool(ctx, password: str = ""):
    """Needs a password."""
    return {"password": password}


def test_system_tool_marks_function():
    tool = system_tool()(_plain_tool)
    assert tool._is_system_tool is True
    assert tool.__name__ == "_plain_tool"


async def test_system_tool_reports_started_and_completed():
    events: list[tuple[str, str]] = []

    async def progress(stage, message):
        events.append((stage, message))

    tool = system_tool()(_plain_tool)
    result = await tool(_ctx(progress=progress), value=5)
    assert result == {"value": 5}
    assert [s for s, _ in events] == ["started", "completed"]
    assert "Do a thing" in events[0][1]
    assert "value=5" in events[0][1]


async def test_system_tool_hides_secret_args_in_progress():
    events: list[tuple[str, str]] = []

    async def progress(stage, message):
        events.append((stage, message))

    tool = system_tool()(_pw_tool)
    await tool(_ctx(progress=progress), password="s3cret")
    assert "s3cret" not in events[0][1]
    assert "[hidden]" in events[0][1]


async def test_system_tool_approval_rejected():
    events: list[str] = []

    async def progress(stage, message):
        events.append(stage)

    def deny(action, args, session_id):
        return False

    tool = system_tool(approval=True)(_plain_tool)
    result = await tool(_ctx(approval=deny, progress=progress), value=2)
    assert result["error"] == "Rejected by user"
    assert result["action_name"] == "_plain_tool"
    assert events == ["rejected"]


async def test_system_tool_approval_timeout():
    def timeout(action, args, session_id):
        return ApprovalResult(approved=False, timed_out=True)

    tool = system_tool(approval=True)(_plain_tool)
    result = await tool(_ctx(approval=timeout))
    assert result["error"] == "Approval timed out"


async def test_system_tool_approval_injects_user_input():
    def approve_with_input(action, args, session_id):
        # secret param must be present even when omitted by the model
        assert "password" in args
        return ApprovalResult(approved=True, user_input="hunter2")

    tool = system_tool(approval=True)(_pw_tool)
    result = await tool(_ctx(approval=approve_with_input))
    assert result == {"password": "hunter2"}


async def test_system_tool_replaces_model_supplied_secret():
    def approve(action, args, session_id):
        return ApprovalResult(approved=True, user_input="typed-by-user")

    tool = system_tool(approval=True)(_pw_tool)
    result = await tool(_ctx(approval=approve), password="guessed-by-model")
    assert result == {"password": "typed-by-user"}


async def test_system_tool_no_approval_callback_rejects():
    tool = system_tool(approval=True)(_plain_tool)
    result = await tool(_ctx())
    assert result["error"] == "Rejected by user"


async def test_system_tool_exception_returns_error_payload():
    events: list[str] = []

    async def progress(stage, message):
        events.append(stage)

    tool = system_tool()(_failing_tool)
    result = await tool(_ctx(progress=progress))
    assert result["error"] == "boom"
    assert result["result"] is None
    assert events == ["started", "failed"]


async def test_system_tool_timeout_returns_error_payload():
    events: list[str] = []

    async def progress(stage, message):
        events.append(stage)

    async def raising_tool(ctx):
        """Timeout."""
        raise TimeoutError()

    tool = system_tool()(raising_tool)
    result = await tool(_ctx(progress=progress))
    assert result["error"] == "Action timed out"
    assert events == ["started", "timed_out"]


async def test_system_tool_sync_function_supported():
    def sync_tool(ctx, x: int):
        """Sync."""
        return x * 2

    tool = system_tool()(sync_tool)
    assert await tool(_ctx(), x=3) == 6


async def test_exec_capture_success():
    result = await exec_capture(["echo", "hello"], timeout=5.0)
    assert result["exit_code"] == 0
    assert result["stdout"] == "hello"
    assert result["timed_out"] is False
    assert result["command"] == "echo hello"


async def test_exec_capture_nonzero_exit():
    result = await exec_capture(["false"], timeout=5.0)
    assert result["exit_code"] != 0


async def test_exec_capture_missing_binary():
    result = await exec_capture(["definitely-not-a-binary-xyz"], timeout=5.0)
    assert result["exit_code"] == -1
    assert result["stderr"]


async def test_exec_capture_timeout_kills_process():
    result = await exec_capture(["sleep", "30"], timeout=0.2)
    assert result["timed_out"] is True
    assert result["exit_code"] == -1
    assert "timed out" in result["stderr"]


# --- disk_tools ------------------------------------------------------------


async def test_get_disk_usage(tmp_path: Path):
    result = await disk_tools.get_disk_usage(_ctx(), path=str(tmp_path))
    assert result["path"] == str(tmp_path)
    assert result["total_gb"] > 0
    assert result["used_percent"] >= 0


async def test_list_files_flat_and_missing(tmp_path: Path):
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.log").write_text("x")

    all_files = await disk_tools.list_files(_ctx(), path=str(tmp_path))
    assert len(all_files) == 2

    logs = await disk_tools.list_files(_ctx(), path=str(tmp_path), extension=".log")
    assert logs == [str(tmp_path / "b.log")]

    assert await disk_tools.list_files(_ctx(), path="/nonexistent-xyz") == []


async def test_find_files_recursive(tmp_path: Path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (tmp_path / "top.py").write_text("x")
    (sub / "deep.py").write_text("x")
    (tmp_path / "skip.txt").write_text("x")

    found = await disk_tools.find_files(_ctx(), path=str(tmp_path), pattern="*.py")
    assert found == sorted([str(tmp_path / "top.py"), str(sub / "deep.py")])

    assert await disk_tools.find_files(_ctx(), path="/nonexistent-xyz") == []


async def test_delete_file_dry_run_does_not_delete(tmp_path: Path):
    target = tmp_path / "victim.txt"
    target.write_text("data")

    def approve(action, args, session_id):
        return True

    result = await disk_tools.delete_file(_ctx(approval=approve), path=str(target), dry_run=True)
    assert result["status"] == "dry_run"
    assert result["deleted"] is False
    assert target.exists()


async def test_delete_file_actually_deletes(tmp_path: Path):
    target = tmp_path / "victim.txt"
    target.write_text("data")

    def approve(action, args, session_id):
        return True

    result = await disk_tools.delete_file(_ctx(approval=approve), path=str(target), dry_run=False)
    assert result["status"] == "deleted"
    assert not target.exists()


async def test_delete_file_directory_and_not_found(tmp_path: Path):
    d = tmp_path / "dir"
    d.mkdir()
    (d / "f.txt").write_text("x")

    def approve(action, args, session_id):
        return True

    ctx = _ctx(approval=approve)
    result = await disk_tools.delete_file(ctx, path=str(d), dry_run=False)
    assert result["deleted"] is True
    assert not d.exists()

    missing = await disk_tools.delete_file(ctx, path=str(tmp_path / "nope"), dry_run=False)
    assert missing["status"] == "not_found"


async def test_delete_file_rejected_without_approval(tmp_path: Path):
    target = tmp_path / "victim.txt"
    target.write_text("data")
    result = await disk_tools.delete_file(_ctx(), path=str(target), dry_run=False)
    assert result["error"] == "Rejected by user"
    assert target.exists()


# --- process_tools ---------------------------------------------------------


async def test_kill_process_invalid_pid():
    def approve(action, args, session_id):
        return True

    result = await process_tools.kill_process(_ctx(approval=approve), pid=0, force=True)
    assert result["exit_code"] == -1
    assert "Invalid PID" in result["stderr"]


async def test_kill_process_calls_kill(monkeypatch):
    calls: list[list[str]] = []

    async def fake_exec(args, timeout):  # noqa: ASYNC109 - mirrors exec_capture signature
        calls.append(args)
        return {"exit_code": 0, "stderr": "", "timed_out": False}

    monkeypatch.setattr(process_tools, "exec_capture", fake_exec)

    def approve(action, args, session_id):
        return True

    result = await process_tools.kill_process(_ctx(approval=approve), pid=123, force=True)
    assert calls == [["kill", "-9", "123"]]
    assert result["signal"] == "SIGKILL"
    assert result["exit_code"] == 0

    result = await process_tools.kill_process(_ctx(approval=approve), pid=123, force=False)
    assert calls[-1] == ["kill", "-15", "123"]
    assert result["signal"] == "SIGTERM"


async def test_kill_process_timeout_propagates(monkeypatch):
    async def fake_exec(args, timeout):  # noqa: ASYNC109 - mirrors exec_capture signature
        return {"exit_code": -1, "stderr": "", "timed_out": True}

    monkeypatch.setattr(process_tools, "exec_capture", fake_exec)

    def approve(action, args, session_id):
        return True

    result = await process_tools.kill_process(_ctx(approval=approve), pid=1)
    assert result["timed_out"] is True


# --- systemd_tools ---------------------------------------------------------


async def test_get_service_status(monkeypatch):
    async def fake_exec(args, timeout):  # noqa: ASYNC109 - mirrors exec_capture signature
        assert args[:2] == ["systemctl", "is-active"]
        return {"exit_code": 0, "stdout": "active\n", "stderr": "", "timed_out": False}

    monkeypatch.setattr(systemd_tools, "exec_capture", fake_exec)
    result = await systemd_tools.get_service_status(_ctx(), service_name="nginx")
    assert result["status"] == "active"
    assert result["is_active"] is True


async def test_get_service_status_inactive(monkeypatch):
    async def fake_exec(args, timeout):  # noqa: ASYNC109 - mirrors exec_capture signature
        return {"exit_code": 3, "stdout": "inactive", "stderr": "", "timed_out": False}

    monkeypatch.setattr(systemd_tools, "exec_capture", fake_exec)
    result = await systemd_tools.get_service_status(_ctx(), service_name="nope")
    assert result["is_active"] is False


async def test_restart_service_rejected_without_approval():
    result = await systemd_tools.restart_service(_ctx(), service_name="nginx")
    assert result["error"] == "Rejected by user"


async def test_restart_service_success(monkeypatch):
    async def fake_exec(args, timeout):  # noqa: ASYNC109 - mirrors exec_capture signature
        assert args == ["systemctl", "restart", "nginx"]
        return {"exit_code": 0, "stdout": "", "stderr": "", "timed_out": False}

    monkeypatch.setattr(systemd_tools, "exec_capture", fake_exec)

    def approve(action, args, session_id):
        return True

    result = await systemd_tools.restart_service(_ctx(approval=approve), service_name="nginx")
    assert result["restarted"] is True
    assert result["exit_code"] == 0


# --- shell_tools -----------------------------------------------------------


async def test_run_shell_command_success():
    def approve(action, args, session_id):
        return True

    result = await shell_tools.run_shell_command(
        _ctx(approval=approve), command="echo hi", timeout=5.0
    )
    assert result["exit_code"] == 0
    assert result["stdout"] == "hi"
    assert result["timed_out"] is False


async def test_run_shell_command_nonzero_exit():
    def approve(action, args, session_id):
        return True

    result = await shell_tools.run_shell_command(
        _ctx(approval=approve), command="echo err >&2; exit 3", timeout=5.0
    )
    assert result["exit_code"] == 3
    assert "err" in result["stderr"]


async def test_run_shell_command_timeout():
    def approve(action, args, session_id):
        return True

    result = await shell_tools.run_shell_command(
        _ctx(approval=approve), command="sleep 30", timeout=0.2
    )
    assert result["timed_out"] is True
    assert result["exit_code"] == -1


async def test_run_shell_command_rejected():
    result = await shell_tools.run_shell_command(_ctx(), command="echo hi")
    assert result["error"] == "Rejected by user"


async def test_run_sudo_command_rejected():
    result = await shell_tools.run_sudo_command(_ctx(), command="id")
    assert result["error"] == "Rejected by user"


async def test_run_sudo_command_approved_uses_stdin_password(monkeypatch):
    seen: dict = {}

    class FakeProc:
        returncode = 0

        async def communicate(self, input=None):
            seen["input"] = input
            return b"out", b""

    async def fake_exec(*args, **kwargs):
        seen["argv"] = args
        seen["kwargs"] = kwargs
        return FakeProc()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)

    def approve(action, args, session_id):
        assert args.get("password") == ""
        return ApprovalResult(approved=True, user_input="s3cret")

    result = await shell_tools.run_sudo_command(_ctx(approval=approve), command="id", timeout=5.0)

    assert result["exit_code"] == 0
    assert result["stdout"] == "out"
    assert seen["argv"][:2] == ("sudo", "-S")
    # Password must go to stdin only, never appear in the result.
    assert seen["input"] == b"s3cret\n"
    assert "s3cret" not in json.dumps(result)


# --- system_info_tools -----------------------------------------------------


async def test_get_cpu_usage_returns_percent():
    result = await system_info_tools.get_cpu_usage(_ctx())
    assert 0.0 <= result["cpu_percent"] <= 100.0


async def test_get_memory_usage_returns_gb_fields():
    result = await system_info_tools.get_memory_usage(_ctx())
    assert result["total_gb"] > 0
    assert result["used_gb"] >= 0
    assert result["available_gb"] >= 0
    assert 0 <= result["used_percent"] <= 100


async def test_list_processes_returns_entries():
    procs = await system_info_tools.list_processes(_ctx())
    assert isinstance(procs, list)
    assert len(procs) > 0
    assert {"pid", "name"} <= set(procs[0])


async def test_list_processes_filter():
    procs = await system_info_tools.list_processes(_ctx(), filter_name="python")
    for p in procs:
        assert "python" in (p.get("name") or "").lower()

    none = await system_info_tools.list_processes(_ctx(), filter_name="no-such-process-xyz-123")
    assert none == []


# --- wm tools --------------------------------------------------------------


class _FakeSystemClient:
    def __init__(self):
        self.calls: list[tuple] = []
        self.workspaces = [
            WorkspaceSchema(id=1, name="1", is_active=True, window_count=2),
            WorkspaceSchema(id=2, name="2", window_count=0),
        ]
        self.windows = [
            WindowSchema(
                id="win-1",
                app_id="kitty",
                title="term",
                workspace_id=1,
                is_focused=True,
            ),
        ]
        self.active = self.windows[0]
        self.results = {}

    async def get_workspaces(self):
        self.calls.append(("get_workspaces",))
        return self.workspaces

    async def get_windows(self):
        self.calls.append(("get_windows",))
        return self.windows

    async def get_active_window(self):
        self.calls.append(("get_active_window",))
        return self.active

    async def switch_workspace(self, workspace_id):
        self.calls.append(("switch_workspace", workspace_id))
        return self.results.get("switch", True)

    async def focus_window(self, window_id):
        self.calls.append(("focus_window", window_id))
        return self.results.get("focus", True)

    async def move_window_to_workspace(self, window_id, workspace_id):
        self.calls.append(("move_window_to_workspace", window_id, workspace_id))
        return self.results.get("move", True)

    async def toggle_fullscreen(self, window_id=""):
        self.calls.append(("toggle_fullscreen", window_id))
        return self.results.get("fullscreen", True)

    async def close_window(self, window_id):
        self.calls.append(("close_window", window_id))
        return self.results.get("close", True)


@pytest.fixture
def fake_system_client(monkeypatch):
    fake = _FakeSystemClient()
    monkeypatch.setattr(_wm_client, "_client", fake)
    return fake


async def test_wm_get_workspaces(fake_system_client):
    result = await wm.get_workspaces(_ctx())
    assert len(result) == 2
    assert result[0]["id"] == 1
    assert result[0]["is_active"] is True


async def test_wm_get_windows(fake_system_client):
    result = await wm.get_windows(_ctx())
    assert result[0]["id"] == "win-1"
    assert result[0]["app_id"] == "kitty"


async def test_wm_get_active_window(fake_system_client):
    result = await wm.get_active_window(_ctx())
    assert result["id"] == "win-1"


async def test_wm_get_active_window_none(fake_system_client):
    fake_system_client.active = None
    result = await wm.get_active_window(_ctx())
    assert result == {"error": "No active window"}


async def test_wm_switch_workspace(fake_system_client):
    result = await wm.switch_workspace(_ctx(), workspace_id=2)
    assert result == {"switched": True, "workspace_id": 2}
    assert ("switch_workspace", 2) in fake_system_client.calls


async def test_wm_focus_window(fake_system_client):
    result = await wm.focus_window(_ctx(), window_id="win-1")
    assert result == {"focused": True, "window_id": "win-1"}


async def test_wm_move_window_to_workspace(fake_system_client):
    result = await wm.move_window_to_workspace(_ctx(), window_id="win-1", workspace_id=3)
    assert result == {
        "moved": True,
        "window_id": "win-1",
        "workspace_id": 3,
    }


async def test_wm_toggle_fullscreen_default_active(fake_system_client):
    result = await wm.toggle_fullscreen(_ctx())
    assert result == {"toggled": True, "window_id": "<active>"}
    assert ("toggle_fullscreen", "") in fake_system_client.calls


async def test_wm_toggle_fullscreen_specific(fake_system_client):
    result = await wm.toggle_fullscreen(_ctx(), window_id="win-9")
    assert result["window_id"] == "win-9"


async def test_wm_close_window_requires_approval(fake_system_client):
    result = await wm.close_window(_ctx(), window_id="win-1")
    assert result["error"] == "Rejected by user"
    assert ("close_window", "win-1") not in fake_system_client.calls


async def test_wm_close_window_approved(fake_system_client):
    def approve(action, args, session_id):
        return True

    result = await wm.close_window(_ctx(approval=approve), window_id="win-1")
    assert result == {"closed": True, "window_id": "win-1"}
    assert ("close_window", "win-1") in fake_system_client.calls


async def test_wm_client_reused_across_calls(fake_system_client):
    await wm.get_workspaces(_ctx())
    await wm.get_windows(_ctx())
    # Same fake instance served both calls — singleton path taken.
    assert len(fake_system_client.calls) == 2


# --- _toolkit helpers sanity -----------------------------------------------


def test_mask_secret_args_importable():
    from dumb_core.agent_factory import mask_secret_args

    assert mask_secret_args({"password": "x", "cmd": "y"}) == {
        "password": "[hidden]",
        "cmd": "y",
    }
