---
name: dumb-core
description: AI daemon (src/dumb_core) - Pydantic AI engine, providers, agent tools (plugins), approvals, secret handling, undo tracking, memory, org.dumbshell.Core D-Bus API. Use when changing anything under src/dumb_core.
---

# dumb-core

Entrypoint `dumb_core.core_endpoint:main`. Must not import `PySide6`.

## Layout

```text
src/dumb_core/
├── api_get.py            # CoreDBusServer, CoreDBusInterface
├── engine.py             # DumbCoreEngine: runs, lock, stop, callbacks
├── text_stream.py        # TextStreamForwarder
├── agent_factory.py      # AgentFactory, EngineDeps, plugin loader, secret masking
├── engine_validation.py  # tool calls/results → IPC payloads
├── providers.py          # provider registry, model discovery and builders
├── model_probe.py        # drops Ollama models without tool support (24 h cache)
├── agent_config.py       # AgentConfigStore
├── long_term_memory.py   # LongTermMemory
├── session_history.py    # SessionHistoryStore
├── history_restore.py    # stored chat → model history
├── undo_tracker.py       # UndoTracker
└── plugins/              # agent tools
```

## D-Bus `org.dumbshell.Core` (`/org/dumbshell/Core`)

- Methods: `Ping`, `SendPrompt`, `Stop`, `ListModels`, `ResolveApproval`.
- Signals: `Progress`, `ApprovalRequested`, `ApprovalClosed(action_id)`,
  `StreamChunk(session_id, delta)`.
- One approval is pending at a time; each waits 30 s, then is rejected as timed out.
  `ApprovalClosed` tells the UI to drop a dialog that timed out or whose run was stopped.

## Engine

- A single `_run_lock`: one prompt at a time, others queue. Per-session parallelism would require
  redesigning approvals, history and stream routing.
- `stop()` cancels the active run and all queued ones; an undoable action finishes first.
- A run stops itself 10 s before `dbus_timeout_seconds`, so the UI never gives up on a live run.
- Config is reloaded on every run; the agent is rebuilt only when model, provider,
  temperature, key or tool search limit changes.
- `AgentConfigStore` falls back to the last loaded config if `dumb-db` is unreachable.
- History holds the last `history_limit` messages in memory; tool returns are capped at 4000 chars.
  After a restart it is rebuilt from the latest messages of the chat in `dumb-db` (text only). It is dropped when the chat
  no longer exists.
- `PromptResponse.error` carries tool errors only when there is no answer.

## Providers

- `ollama` (default, `OLLAMA_BASE_URL`, OpenAI-compatible), `google-gla`, `openai`, `anthropic`.
- `provider:model` in the model name overrides `PromptRequest.provider`.
- The API key is used only when the resolved provider equals the `api_provider` setting.
- `ListModels` returns local Ollama models plus models of the configured key.

## Tools

- Loaded from `plugins/*.py` by path; files starting with `_` are skipped.
- Frequent tools (`_ALWAYS_VISIBLE_TOOLS`) are always visible; the model discovers the rest through
  `ToolSearch` (keyword strategy), so their docstrings must be
  searchable by short English keywords. Its first sentence is the activity message in the UI.
- Decorator: `@system_tool(approval=False, undoable=False)`; first parameter is
  `ctx: RunContext[EngineDeps]`.

| Module | Tools (`*` approval, `+` undoable) |
|---|---|
| `shell_tools` | `run_shell_command*`, `run_sudo_command*` |
| `disk_tools` | `get_disk_usage`, `list_files`, `find_files`, `delete_file*+` |
| `system_info_tools` | `get_cpu_usage`, `get_memory_usage`, `list_processes` |
| `process_tools` | `kill_process*` |
| `systemd_tools` | `get_service_status`, `restart_service*` |
| `memory_tools` | `remember_fact`, `recall_memories`, `forget_memory` |
| `wm` | `get_workspaces`, `get_windows`, `get_active_window`, `switch_workspace`, `focus_window`, `move_window_to_workspace+`, `toggle_fullscreen`, `close_window*` |

## Security

- Destructive or privileged tools require `approval=True`.
- Never call an approval-gated tool from inside another tool.
- Shell-string execution is allowed only in `shell_tools`; elsewhere use argument lists
  (`exec_capture`).
- Subprocesses start with `start_new_session=True`; kill the whole process group on timeout or
  cancellation (`_process.communicate_in_group`).
- Args whose name contains `password`, `secret`, `token`, `api_key` are masked and filled from
  the approval dialog. The sudo password goes through `stdin` only.
- Recursive filesystem walks use `bounded_file_walk` (depth 10, 500 results).

## Undo

- For `undoable` tools a snapshot is taken before execution; if it fails, the tool does not run.
- The entry is committed on success and discarded on failure. A failure marked `partial`
  (something was already changed) is committed too.
- Approved non-undoable actions are recorded as audit entries (`reversible=False`), failed ones
  included; only `dry_run` and `not_found` outcomes are skipped.
- File paths are made absolute before the snapshot, because `dumb-system` has its own cwd.
- `delete_file` with `dry_run` takes no snapshot.

## Memory

- The last 30 facts are injected into instructions, at most 300 chars each and 4000 total
  (the oldest are dropped first).
- Facts are framed as untrusted data, not instructions.
