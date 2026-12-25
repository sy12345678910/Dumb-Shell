# Dumb Shell

**A local-first AI desktop shell and chat for Linux.**

Dumb Shell pairs a native Qt Quick top bar (audio, Wi-Fi, brightness, power) with a local AI launcher backed by Ollama. Routine system controls stay instant and deterministic—you don't need to prompt an LLM just to mute your speakers—while complex tasks, system inspection, and multi-step actions go through an assistant with explicit approval prompts.

![Dumb Shell Promo](docs/Promo.gif)

---

## Features

- **Hybrid Desktop Interface:** Native QML controls for everyday hardware toggles alongside a conversational launcher for system queries and automation.
- **Process-Isolated Design:** UI, AI inference, and storage run as three separate D-Bus services so model latency or crashes never freeze the desktop shell.
- **Human-in-the-Loop Execution:** Destructive or privileged actions (deleting files, killing processes, running shell commands) pause and require explicit confirmation in the UI.
- **Cross-Session Memory:** Persists user facts in SQLite (`memories` table) with automatic context injection and dedicated tools (`remember`, `recall`, `forget`).
- **Customizable UI:** Real-time token streaming, Markdown rendering, font scaling, theme switching, and custom accent palettes.

---

## Architecture

```text
┌─────────────────────────┐          D-Bus          ┌─────────────────────────┐
│        dumb-ui          │ ◄─────────────────────► │        dumb-core        │
│   (PySide6 + Qt QML)    │   org.dumbshell.Core    │   (PydanticAI + Tools)  │
└───────────┬─────────────┘                         └───────────┬─────────────┘
            │                                                   │
            │ D-Bus (org.dumbshell.Db)                          │ D-Bus
            ▼                                                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                                   dumb-db                                   │
│          Async SQLite Storage (Chats, State Snapshots, AI Memory)           │
└─────────────────────────────────────────────────────────────────────────────┘
```

- `dumb-ui`: GPU-accelerated Qt 6 / QML frontend.
- `dumb-core`: Async agent daemon built on PydanticAI and Ollama.
- `dumb-db`: Async SQLite service (`aiosqlite`) managing chat history, state snapshots, and long-term memory.

---

## Quick Start

### Prerequisites

- Linux (Wayland or X11)
- Python `3.12` or `3.13`
- [uv](https://astral.sh)
- [Ollama](https://ollama.com) running locally with a tool-calling model (e.g., `gemma4:e4b` or `qwen3.5-coder:9b`)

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

> **Note:** Until the unified launcher is ready, start each service in a separate terminal tab or window.

```bash
# Terminal 1: Database D-Bus service
uv run dumb-db

# Terminal 2: AI core D-Bus service
uv run dumb-core

# Terminal 3: QML desktop shell
uv run dumb-ui
```

or even simplier:

```bash
cd src
uv run main.py
```

---

## Roadmap (`v0.2+`)

- [ ] **Sandboxed Third-Party Plugins:** Isolated execution of external plugins and MCP servers via `bwrap` (Bubblewrap).
- [ ] **Settings for TopBar:** Create a new settings for TopBar, which help hide and change position.
- [ ] **Wayland Compositor IPC:** Native window management integration (`Hyprland` / `Sway` / `Labwc`) and slide-out App Drawer.
- [ ] **Action Undo Stack:** Revert recent system modifications made by the assistant.
- [ ] **App Panel:** Create a new panel, where you can see runable applications and see all apps.  
---

## License

This project is licensed under the [MIT License](LICENSE).