# here's main rules for project

## dirs
frontend: here's all QML code and ui. You can't make some backend.
facades_for_qml: here's all facades. For every module here's file. All communication with frontend is here. Also, modules here is dumb and don't know about logic.
chat: here's all logic for chat's: repositories, connections, etc. Here's one facade for communication. You can't bypass it. 
snapshots: here's all contract with `~/.config/dumb_shell/snapshot.json`. Also, here save state of system. `BaseSnapshot is loading, but child classes collect data for snapshots.
schemas: here's all schemas.

## 1. Core Philosophy & Process Separation
- **`dumb-shell` (UI Process):** Lightweight `PySide6 + QML` desktop overlay/shell. NEVER import `aifunckit`, `numpy`, `onnxruntime`, or heavy ML libraries inside the UI process.
- **`dumb-core` (Background Daemon):** Separate process hosting `AIFuncKit` and plugins. Communicates with the UI strictly via **D-Bus** (`org.dumbshell.Core`).
- **Plugins:** Pure Python modules inside `dumb-core`. NEVER import `PySide6` or Qt inside plugins.

## 2. Backend & System Communication Rules
- **No Polling:** Never use `QTimer` loops to poll hardware state. Always use event-driven mechanisms (`QProcess` with `pactl subscribe` / `nmcli monitor`, `QFileSystemWatcher` for `/sys/class/backlight`, or `QtDBus`).
- **System Drivers Hierarchy:**
  - Stateful sensors/controls (`GetAudio`, `GetBrightness`, `GetWifi`) inherit from `GetDataFromSystem` (using `QABCMeta`) and expose `valueChanged` signal.
  - Stateless action executors (`PowerController`, `AppLauncher`) inherit directly from `QObject`.
  - All system interactions are exposed to QML exclusively through `CommunicationWithSystemFacade`.
  - Don't use `@staticmethod`.
  - Don't make files, where you put everything. Use SRP principle.

## 3. Storage & Schemas
- **Settings (`~/.config/dumb-shell/state.json`):** Managed via `Pydantic` nested models (`ShellSnapshotSchema`), saved with debounce (`QTimer`) and atomic write (`os.replace`).
- **Chat History (`~/.local/share/dumb-shell/chat.db`):** Managed asynchronously via `aiosqlite` using `DatabaseConnection` + `ChatSessionRepository` + `MessageRepository` + `ChatUnitOfWork` + `ChatStorageFacade`.
- **Single Messages Table:** NEVER create dynamic per-session tables (`chat_<hash>`). Use a single `messages` table with `FOREIGN KEY (session_id) REFERENCES chats(session_id) ON DELETE CASCADE`.
- **Schemas:** Keep `ChatSessionSchema` and `ChatMessageSchema` strictly separated. Never leave dead/duplicate alias classes.

## 4. QML & Frontend Rules
- **Component Size:** Keep QML files small and modular (target < 80 lines per file). Extract list delegates (`*Item.qml`) and reusable primitives (`ShellPopup.qml`, `TopBarButton.qml`).
- **Directives:** Always place `pragma Singleton` or `pragma ComponentBehavior: Bound` at the very top of `.qml` files, BEFORE any `import` statements.
- **Styling:** Never hardcode colors. Always use properties and helper functions from the `Theme` singleton (`Theme.bg`, `Theme.surface`, `Theme.textPrimary`, `Theme.accent`, `Theme.icon(...)`).

## 5. Code Quality
- Python 3.12–3.13, strict type annotations (`| None`, `list[...]`, `dict[...]`).
- Do not leave unused variables, duplicate methods, or backward-compatibility stubs unless explicitly requested.
## Data Modeling & Strict Typing (`Pydantic`)
- **No Raw Dictionaries for Domain Data:** NEVER pass untyped `dict` or `dict[str, Any]` between services, drivers, repositories, or facades (e.g., Wi-Fi networks, audio state, chat items, IPC payloads). Always define strict `Pydantic` `BaseModel` schemas with `model_config = ConfigDict(extra="forbid")`.
- **Serialize Only at Boundaries:** Keep data as `Pydantic` models throughout the entire Python backend. Convert to primitives (`.model_dump()` / `.model_dump_json()`) ONLY at the outermost boundary when passing data into QML properties, D-Bus signals, or SQLite/JSON storage.
