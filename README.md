# Dumb Shell

**A local-first AI desktop shell and chat for Linux.**

Dumb Shell pairs a native Qt Quick top bar (audio, Wi-Fi, brightness, power) with a local AI launcher backed by Ollama. Routine system controls stay instant and deterministic—you don't need to prompt an LLM just to mute your speakers—while complex tasks, system inspection, and multi-step actions go through an assistant with explicit approval prompts.

![Dumb Shell Promo](docs/Promo.gif)

---

## Features

- **Hybrid Desktop Interface:** Native QML controls for everyday hardware toggles (audio, Wi-Fi, brightness, power), clock/calendar, and schema-driven settings alongside a conversational launcher for system queries and automation.
- **Process-Isolated Design:** UI, AI inference, and storage run as three separate D-Bus services so model latency or crashes never freeze the desktop shell.
- **Human-in-the-Loop Execution:** Destructive or privileged actions (`delete_file`, `kill_process`, `restart_service`, `run_shell_command`, `run_sudo_command`) pause and require explicit confirmation in the UI (with masked password input for `sudo`).
- **Cross-Session Memory:** Persists user facts in SQLite (`memories` table in `chat.db`) with automatic, sanitized context injection and dedicated tools (`remember_fact`, `recall_memories`, `forget_memory`).
- **Customizable UI:** Real-time token streaming, Markdown rendering, font scaling & family selection, light/dark theme switching, accent color presets, and localization (`uk`, `en`, `de`, `es`).

---

## Architecture

```text
┌─────────────────────────┐          D-Bus          ┌─────────────────────────┐
│        dumb-ui          │ ◄─────────────────────► │        dumb-core        │
│   (PySide6 + Qt QML)    │   org.dumbshell.Core    │   (PydanticAI + Tools)  │
└───────────┬─────────────┘                         └───────────┬─────────────┘
            │                                                   │
            │ D-Bus (org.dumbshell.Db)                          │ D-Bus (org.dumbshell.Db)
            ▼                                                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                                   dumb-db                                   │
│                                                                             │
│    SQLite (`chat.db`: Chats, Messages, Memory) + JSON Snapshot Files (UI)   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

- `dumb-ui`: GPU-accelerated Qt 6 / QML frontend.
- `dumb-core`: Async agent daemon built on PydanticAI and Ollama, with built-in plugins for system info, disk, processes, systemd, shell/`sudo`, and memory.
- `dumb-db`: Async D-Bus storage service managing chat history and long-term memory in SQLite (`aiosqlite`), plus schema-validated JSON snapshot files (e.g., UI settings under `~/.config/dumb_shell/snapshots/ui/`).

---

## Quick Start

### Prerequisites

- Linux (Wayland or X11)
- Python `3.12` or `3.13`
- [uv](https://astral.sh)
- [Ollama](https://ollama.com) running locally with a tool-calling model (default: `gemma4:e4b`; override the endpoint with `OLLAMA_BASE_URL`, default `http://localhost:11434`)
### Installation

```bash

git clone https://github.com/sy12345678910/Dumb-Shell.git


cd Dumb-Shell


uv sync

```

Pull a local model with tool support:

```bash

ollama pull gemma4:e4b

```

### Running

Start all three services with the basic launcher (`src/main.py`):

```bash

uv run python src/main.py

```

Or run each service in a separate terminal tab/window (useful for inspecting logs independently):

```bash
# Terminal 1: Database D-Bus service
uv run dumb-db

# Terminal 2: AI core D-Bus service
uv run dumb-core

# Terminal 3: QML desktop shell
uv run dumb-ui
```

> **Note:** `src/main.py` spawns all three processes directly without readiness checks or auto-restart supervision yet.

### Development

```bash
uv sync --extra dev
uv run ruff check src tests
uv run 
pytest
```

---

## Roadmap (`v0.2+`)

- [ ] **Sandboxed Third-Party Plugins:** Isolated execution of external plugins and MCP servers via `bwrap` (Bubblewrap).
- [ ] **Settings for TopBar:** Add settings to hide and reposition the TopBar.
- [ ] **Wayland Compositor IPC:** Native window management integration (`Hyprland` / `Sway` / `Labwc`) and slide-out App Drawer.
- [ ] **Action Undo Stack:** Revert recent system modifications made by the assistant.
- [ ] **App Panel:** Add a panel to view running and installed applications.
--- 

## License

This project is licensed under the [MIT License](LICENSE).