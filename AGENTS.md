# Project Rules & Architecture Guide (`dumb_shell`)

## 1. Repository Layout

```text
src/
├── dumb_ui/                    # PySide6 + QML desktop overlay process (`dumb-ui`)
│   ├── ui_endpoint.py          # App entrypoint, Localization (QTranslator), QML context wiring
│   ├── async_runner.py         # AsyncOperationRunner (QThreadPool + asyncio.run + DumbDbClient)
│   ├── api_client/             # QtDBus client (DBusRequester, CoreDBusAdapter) for org.dumbshell.Core
│   ├── chat/                   # UI-side ChatService, session/message services, QAbstractListModels
│   ├── settings/               # SettingsService + commands (GetSchemaFieldsCommand, SetSettingValueCommand)
│   ├── communication_with_system/  # Event-driven hardware/OS drivers (audio, brightness, wifi/, power, terminal)
│   ├── facades_for_qml/        # Thin QML-facing QObject facades (one module per domain)
│   └── frontend/               # QML UI, Theme singleton, components/, icons/, i18n/ (*.ts / *.qm)
├── dumb_system/                # Hardware daemon process (`dumb-system`, no PySide6)
│   ├── system_endpoint.py      # Daemon entrypoint, signal handlers
│   ├── dbus_api.py             # dbus-fast server (SystemServer, SystemInterface) on org.dumbshell.System
│   ├── client.py               # Async dbus-fast DumbSystemClient
│   └── hardware/               # asyncio hardware drivers (no Qt, no polling loops)
│       ├── _proc.py            # run/spawn_detached/spawn_streaming subprocess helpers
│       ├── audio.py            # pactl subscribe events + wpctl volume/mute (AudioController)
│       ├── brightness.py       # sysfs backlight + `brightnessctl -m` monitor (BrightnessController)
│       ├── power.py            # systemctl power actions (PowerController)
│       ├── terminal.py         # terminal emulator spawn
│       ├── manager.py          # SystemManager aggregating controllers + change callbacks
│       └── wifi/               # nmcli-backed Wi-Fi (methods/nmcli parse, scanner, monitor, actions, service)
│   └── wm/                     # Wayland compositor adapters on shared/wm_schemas.py
│       ├── base_wm.py          # BaseWmAdapter ABC + _send_socket_request/_stream_socket_lines helpers
│       ├── factory.py          # detect_wm_name()/create_wm_adapter() — lazy imports, NullWmAdapter fallback
│       ├── hyprland.py         # Hyprland .socket.sock JSON IPC + .socket2.sock events
│       ├── sway.py             # i3-ipc binary protocol — I3WmAdapter + SwayWmAdapter
│       ├── niri.py             # Niri $NIRI_SOCKET JSON-lines IPC + event stream
│       ├── kwin.py             # KWin Wayland: /VirtualDesktopManager + loadScript/run D-Bus bridge
│       ├── null_wm.py          # NullWmAdapter safe no-op for unsupported sessions
│       └── parsers/            # Pure payload→schema parsers (hyprland_parser.py)
├── dumb_core/                  # Background AI daemon process (`dumb-core`, no PySide6)
│   ├── core_endpoint.py        # Daemon entrypoint, signal handlers, wires DumbDbClient into engine
│   ├── api_get.py              # dbus-fast server (CoreDBusServer, CoreDBusInterface) on org.dumbshell.Core
│   ├── engine.py               # DumbCoreEngine orchestrating streaming runs, locks, stop/resume, callbacks
│   ├── agent_factory.py        # AgentFactory, EngineDeps, ApprovalResult, @system_tool loader, secret masking
│   ├── engine_validation.py    # Maps Pydantic AI tool calls/outputs to IPC payloads & secret masking
│   ├── agent_config.py         # AgentConfigStore reading ('ui', 'settings') snapshot from dumb-db
│   ├── long_term_memory.py     # LongTermMemory facade over dumb-db `memories` table
│   ├── session_history.py      # In-memory SessionHistoryStore (last N messages per session)
│   └── plugins/                # Pure-Python Pydantic AI tools loaded dynamically from `plugins/*.py`
│       ├── _toolkit.py         # @system_tool decorator, bounded_file_walk, exec_capture (`_` = not a tool module)
│       ├── shell_tools.py      # run_shell_command, run_sudo_command
│       ├── disk_tools.py       # disk usage, file listing/search, delete_file
│       ├── system_info_tools.py# CPU/RAM usage, process listing
│       ├── process_tools.py    # kill_process
│       ├── systemd_tools.py    # service status/restart
│       └── memory_tools.py     # remember_fact, recall_memories, forget_memory
├── dumb_db/                    # Storage daemon process (`dumb-db`, no PySide6)
│   ├── db_endpoint.py          # Daemon entrypoint
│   ├── dbus_api.py             # dbus-fast server (DbServer, DbInterface) on org.dumbshell.Db
│   ├── client.py               # Async dbus-fast DumbDbClient (sole client API for chat, memory, snapshots, settings)
│   ├── topbar.py               # TopBarRepository + TopBarStorageFacade for TopBar.json layout (shared/top_bar_schema.py)
│   ├── chat_db/                # DatabaseConnection, repos (session, message, memory), ChatUnitOfWork, ChatStorageFacade
│   └── snapshots/              # SnapshotRepository (Ui/Agent subclasses) + SnapshotStorageFacade
└── shared/                     # Shared Pydantic schemas & D-Bus constants (no PySide6)
    ├── dbus_service_names.py   # org.dumbshell.Core & org.dumbshell.Db names/paths/interfaces
    ├── chat_schemas.py         # ChatSessionSchema, ChatMessageSchema
    ├── memory_schemas.py       # MemoryEntrySchema
    ├── ipc_schemas.py          # PromptRequest, ProgressPayload, ApprovalRequestPayload, PromptResponse, Chat*Request
    ├── settings_schemas.py     # SettingsSchema (drives dynamic settings UI), SettingsMemento, ACCENT_PRESETS
    ├── snapshot_schemas.py     # SNAPSHOT_SCHEMAS registry (currently only ('ui', 'settings') → SettingsSchema)
    └── system_schemas.py       # AudioStateSchema, WifiNetworkSchema, WifiScanResult, WifiStatusSchema
```

## 2. Process Separation & IPC Contracts

- **`dumb-ui` (`dumb_ui.ui_endpoint:main`):** Lightweight `PySide6 + QML` desktop shell.
  - `AsyncOperationRunner` submits storage operations concurrently on `QThreadPool` (each gets its own `DumbDbClient`); `busy` is true while any operation is in flight.
  - Exposes QML context properties: `sysFacade`, `coreFacade`, `chatFacade`, `settingsFacade`, `snapshotFacade` (legacy theme overlap — prefer `settingsFacade`), and `localization`.
  - Never import `pydantic-ai` or `aiosqlite` in `dumb_ui`.
  - Keep `facades_for_qml/` thin: delegate state, formatting, and business logic to dedicated service modules (do not grow files like `core_facade.py` with inline state/pipeline classes).
- **`dumb-system` (`dumb_system.system_endpoint:main`):** Hardware daemon hosting asyncio drivers.
  - D-Bus interface: `org.dumbshell.System` at `/org/dumbshell/System`.
  - Methods: `Ping`, `GetAudioState`, `SetVolume`, `ToggleMute`, `GetBrightness`, `SetBrightness`, `GetWifiStatus`, `ConnectWifi`, `DisconnectWifi`, `SetWifiRadio`, `RefreshWifi`, `PowerAction`, `StartTerminal`, `GetWorkspaces`, `GetWindows`, `GetActiveWindow`, `SwitchWorkspace`, `FocusWindow`, `MoveWindowToWorkspace`, `ToggleFullscreen`, `CloseWindow`.
  - Signals: `AudioChanged(payload_json)`, `BrightnessChanged(value)`, `WifiChanged(payload_json)`, `WmChanged(payload_json)` — payloads are pydantic models (`shared/system_schemas.py`, `shared/wm_schemas.py`) serialized to JSON.
  - `SystemManager` (`hardware/manager.py`) owns `AudioController`, `BrightnessController`, `WifiService`, `PowerController`; `SystemInterface.start()` boots them on the server loop.
  - `wm/` hosts `BaseWmAdapter` implementations for Wayland compositors (hyprland, sway/i3, niri); `create_wm_adapter()` lazily imports only the detected adapter and returns `NullWmAdapter` for anything else — never return `None`.
  - UI talks to it via `dumb_ui/api_client/system_adapter.py` (`SystemDBusAdapter`, QtDBus) behind `SystemFacade` (`facades_for_qml/system_facade.py`, exposed as `sysFacade`).
- **`dumb-core` (`dumb_core.core_endpoint:main`):** Separate daemon hosting `PydanticAI` and plugins.
  - D-Bus interface: `org.dumbshell.Core` at `/org/dumbshell/Core`.
  - Methods: `Ping`, `SendPrompt`, `Stop`, `ListModels`, `ResolveApproval`.
  - Signals: `Progress`, `ApprovalRequested`, `StreamChunk(session_id, delta)`.
  - `DumbCoreEngine` serializes runs with a single `_run_lock`: one prompt executes at a time; a concurrent `SendPrompt` waits for the active run (bounded by the D-Bus call timeout). This is intentional for the single-user shell — do not add per-session parallelism without redesigning approvals/history/stream routing.
  - `PromptRequest.provider` is a pydantic-ai provider prefix. `"ollama"` uses the OpenAI-compatible endpoint (`OpenAIChatModel`); any other value is forwarded to pydantic-ai as a `provider:model` string. The UI currently exposes only `ollama`.
  - Must not import `PySide6` (enforced via Ruff `TID251`).
- **`dumb-db` (`dumb_db.db_endpoint:main`):** Single source of truth for persisted data.
  - D-Bus interface: `org.dumbshell.Db` at `/org/dumbshell/Db`.
  - Methods: `Ping`, `CreateChat`, `GetChat`, `ListChats`, `UpdateChat`, `AddMessage`, `GetMessages`, `DeleteChat`, `ChatExists`, `AddMemory`, `ListMemories`, `DeleteMemory`, `GetSnapshot`, `SaveSnapshot`, `DeleteSnapshot`, `SaveSettings`, `LoadSettings`, `GetTopBarLayout`, `SaveTopBarLayout`, `MoveTopBarItem`.
  - No other process may read or write `chat.db` or snapshot JSON files directly — always go through `DumbDbClient`.
  - `DbInterface` keeps one shared `ChatStorageFacade`/SQLite connection for the daemon's lifetime (serialized by an internal lock); tests inject `chat_storage_factory` for per-call facades.
  - Must not import `PySide6`.
- **`shared/`:** Cross-process contracts only. Must not import `PySide6`.

## 3. Storage & Schemas

- **Chat & Memory DB (`$XDG_DATA_HOME/dumb_shell/chat.db`, default `~/.local/share/dumb_shell/chat.db`):**
  - Managed asynchronously via `aiosqlite` in WAL mode with `PRAGMA foreign_keys = ON`.
  - Tables: `chats`, `messages` (single table with `FOREIGN KEY (session_id) REFERENCES chats(session_id) ON DELETE CASCADE` — NEVER create per-session tables like `chat_<hash>`), and `memories`.
  - Access pattern: `DatabaseConnection` + `ChatSessionRepository` / `MessageRepository` / `MemoryRepository` + `ChatUnitOfWork` + `ChatStorageFacade`.
- **Snapshots (`$XDG_CONFIG_HOME/dumb_shell/`, default `~/.config/dumb_shell/`):**
  - One JSON file per `(owner, name)` inside `ui/` or `agent/`, written atomically via temp file + `os.replace`, validated against `SNAPSHOT_SCHEMAS`.
  - Only active snapshot key: `("ui", "settings")` (`SettingsSchema`). `SettingsSchema` is the single source of truth for UI *and* agent runtime config (`default_model`, `temperature`, `history_limit` are read by `AgentConfigStore` in dumb-core via `LoadSettings`).
- **TopBar layout (`$XDG_CONFIG_HOME/dumb_shell/TopBar.json`):**
  - Single JSON file validated by `TopBarLayoutSchema` (`shared/top_bar_schema.py`), managed by `dumb_db/topbar.py` (`TopBarRepository` + `TopBarStorageFacade`). Exposed via `GetTopBarLayout`/`SaveTopBarLayout`/`MoveTopBarItem`; `MoveTopBarItem` takes `index = -1` over D-Bus to append.
- **Data Modeling (`Pydantic`):**
  - Define strict `BaseModel` schemas with `model_config = ConfigDict(extra="forbid")`.
  - Keep `ChatSessionSchema`, `ChatMessageSchema`, and `MemoryEntrySchema` separated; avoid dead/duplicate alias classes.
  - Pass typed Pydantic models internally; serialize (`.model_dump()` / `.model_dump_json()`) only at process/storage/QML boundaries. Do not copy existing raw-`dict` patterns (e.g., Wi-Fi scan dicts, plugin return dicts, nested JSON strings like `action_json`/`actions_json`/`args_json`) into new code.

## 4. System Drivers & Async Rules

- **No Polling Loops:** Never use periodic timers to poll hardware state. Use event-driven mechanisms: `pactl subscribe` / `nmcli monitor` / `brightnessctl -m` reader tasks, or on-demand reads via D-Bus getters. Single-shot delayed refreshes are allowed strictly for debouncing/settling (audio volume settle, Wi-Fi radio wakeup, monitor debounce).
- **Driver Hierarchy (`dumb_system/hardware/`):**
  - Stateful controllers (`AudioController`, `BrightnessController`, `WifiService`) take an `on_change` callback and push typed pydantic payloads; `SystemManager` fans them out to D-Bus signals.
  - Stateless executors (`PowerController`, `terminal.start_terminal`) spawn detached processes via `_proc.spawn_detached`.
  - All subprocess work goes through `hardware/_proc.py` (`run` with timeout+reap, `spawn_detached`, `spawn_streaming`); kill and reap timed-out processes.
  - Wi-Fi follows the `wifi/` subpackage split: `nmcli.py` (pure parsing), `methods.py` (queries), `scanner.py`, `monitor.py`, `actions.py`, `service.py` (orchestration + state).
- **Exposure:** QML reaches hardware exclusively via `sysFacade` (`SystemFacade` → `SystemDBusAdapter` → `org.dumbshell.System`); other daemons use `DumbSystemClient`.

## 5. `dumb-core` Plugins & Security Rules

- Every tool function must be decorated with `@system_tool()` (or `@system_tool(approval=True)` for destructive/privileged operations).
- Prefer `asyncio.create_subprocess_exec` with argument lists. Interactive shell tools (`run_shell_command`, `run_sudo_command`) are the sanctioned exception — they exist precisely to run arbitrary commands, so they MUST keep `@system_tool(approval=True)` and must never log or return secrets (sudo password goes via `stdin` only). Do not add new shell-string tools without the same gating.
- Never call an `@system_tool(approval=True)` tool from inside another tool (causes double approval prompts and bypass risk).
- Always kill and reap timed-out subprocesses (`proc.kill(); await proc.wait()`).
- Keep secret handling intact: use `SECRET_ARG_MARKERS` / `mask_secret_args`, inject `sudo` passwords exclusively via `stdin`, and never log/return secrets.
- Guard recursive filesystem operations (`rglob`) with depth/result limits or path checks.
- Do not put unrelated helpers or multiple domains into one giant module — follow SRP (split new tools into focused files under `plugins/`, and note `load_tools_from_dir` imports `*.py` by path so helper modules should start with `_` or live outside `plugins/`).

## 6. QML & Frontend Rules

- **Component Size:** Keep QML files small and modular (target < 80 lines). Extract delegates and reusable primitives into `components/ui_components/`.
- **Directives:** Always place `pragma Singleton` or `pragma ComponentBehavior: Bound` at line 1, **before** any `import` statements.
- **Styling:** Never hardcode hex colors outside `Theme.qml`. Use `Theme` tokens (`Theme.bg`, `Theme.surface`, `Theme.surfaceHover`, `Theme.border`, `Theme.textPrimary`, `Theme.textSecondary`, `Theme.accent`, `Theme.accentHover`, `Theme.icon(...)`). Do not reference icons missing from `src/dumb_ui/frontend/icons/`.
- **Localization:** Wrap user-visible strings in `qsTr(...)` / `qsTranslate(...)` and keep `src/dumb_ui/frontend/i18n/{en,de,es}.ts` (and compiled `.qm`) in sync. Avoid hardcoded UI strings in Python models/presenters.
- **Active Settings UI:** `components/topbar/settings/SettingsPopup.qml` (instantiated from `TopBar.qml` via the `settings` qmldir module) + `DynamicSettingsTab.qml` + `tabs/{InterfaceTab,AITab,SystemTab}.qml` + `controls/` — all driven by `SettingsSchema` through `settingsFacade.getSchemaFields(category)`; every control calls `setValue` + `autoSave`. The legacy popup (`topbar/SettingsPopup.qml`, `LeftBar`, `SettingPage`, `GeneralTab`, `AppearanceTab`) has been removed — do not reintroduce hardcoded settings UI.
- **Avoid Duplicate Side Effects:** Keep `Theme` / `localization` sync bindings in one place (`src/dumb_ui/frontend/SettingsSync.qml`, listening to `settingsFacade`; instantiated once by each root window, `main.qml` and `ShellMain.qml`), rather than duplicating imperative updates across individual tabs or roots.

## 7. Running Locally

There is no launcher/autostart yet — start the daemons before the UI (order does not strictly matter, but `dumb-db` should be up before chat operations):

```bash
uv run dumb-db &
uv run dumb-system &
uv run dumb-core &
uv run dumb-ui
```

If a daemon is not running, D-Bus calls block until the call timeout — check `busctl --user list | grep dumbshell` when something hangs.

## 8. Code Quality & Tooling

- Python `>=3.12,<3.14` with modern type annotations (`| None`, `list[...]`, `dict[...]`, PEP 695 generics where appropriate).
- Do not use `@staticmethod` in new code (avoid copying legacy usages in `core_facade.py` and `dumb_db/snapshots/`).
- Follow SRP: keep modules focused and avoid dumping unrelated classes into one file.
- Do not leave dead code, commented-out test suites, unused QML components, or backward-compatibility stubs unless explicitly requested.
- Avoid silently swallowing exceptions (`except Exception: return [] / None`) without logging.
- Verification commands — run the full CI suite locally with a single command:
  - `make check` — runs `ruff check`, `ruff format --check`, `basedpyright`, `pyside6-qmllint` (QML), and `pytest` (same steps as `.github/workflows/ci.yml`)
  - Individual steps: `make lint`, `make format` (auto-fix), `make format-check`, `make typecheck`, `make qmllint`, `make test`
