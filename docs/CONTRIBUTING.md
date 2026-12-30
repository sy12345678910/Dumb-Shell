# Contributing

Thanks for your interest in Dumb Shell! This guide covers how to set up the
development environment, the checks we run, and the conventions the codebase
follows. For the system design itself, see
[ARCHITECTURE.md](ARCHITECTURE.md); `AGENT.md` in the repo root is the
authoritative rules file for automated agents and contains the same
constraints in more detail.

## Development setup

### Prerequisites

- Linux (Wayland or X11)
- Python `3.12` or `3.13`
- [uv](https://astral.sh)
- [Ollama](https://ollama.com) running locally with a tool-calling model
  (default: `gemma4:e4b`; override the endpoint with `OLLAMA_BASE_URL`,
  default `http://localhost:11434`)

### Install

```bash
git clone https://github.com/sy12345678910/Dumb-Shell.git
cd Dumb-Shell
uv sync
```

Pull a local model with tool support:

```bash
ollama pull gemma4:e4b
```

## Running

Start all three services with the basic launcher (`src/main.py`):

```bash
uv run python src/main.py
```

Or run each service in a separate terminal (useful for inspecting logs
independently):

```bash
# Terminal 1: Database D-Bus service
uv run dumb-db

# Terminal 2: AI core D-Bus service
uv run dumb-core

# Terminal 3: QML desktop shell
uv run dumb-ui
```

> **Note:** `src/main.py` spawns all three processes directly without
> readiness checks or auto-restart supervision yet.

## Code quality & verification

CI runs the following on every push and pull request (see
`.github/workflows/ci.yml`). To run the exact same suite locally:

```bash
make check    # lint + format-check + typecheck + qmllint + pytest
```

Or run the steps individually:

```bash
uv run ruff check src tests          # lint (line length 100)
uv run ruff format --check src tests # formatting
uv run basedpyright                  # type checking (src/)
uv run pytest                        # tests + coverage (>= 75%)
uv run pyside6-qmllint \
  -I src/dumb_ui/frontend \
  -I src/dumb_ui/frontend/components \
  $(find src/dumb_ui/frontend -name '*.qml')  # QML lint
```

Run them locally before opening a PR. `uv run pytest` enforces
`--cov-fail-under=75`, so keep coverage up when adding code.

### Pre-commit hooks

Install the hooks once:

```bash
uv run pre-commit install
```

`.pre-commit-config.yaml` wires up `ruff check --fix`, `ruff format`, and
`pyside6-qmllint` for changed `.qml` files. The hooks run through `uv`, so
they always use the project's locked tool versions.

## Conventions

The short version — `AGENT.md` and `docs/ARCHITECTURE.md` have the full
detail:

- **Python `>=3.12,<3.14`**, modern type annotations (`| None`,
  `list[...]`, PEP 695 generics). No `@staticmethod` in new code.
- **Process boundaries are contracts.** `dumb-ui` must never import
  `pydantic-ai`/`aiosqlite`; `dumb-core`, `dumb-db`, `dumb-system`, and
  `shared` must never import `PySide6` (enforced by Ruff `TID251`). Only
  `dumb-db` touches `chat.db` and snapshot files — everyone else goes through
  `DumbDbClient`.
- **Pydantic models at the boundaries.** Define strict schemas
  (`extra="forbid"`); serialize only at process/storage/QML boundaries.
  Avoid raw-`dict` patterns in new code.
- **No polling loops** for hardware — use event-driven drivers
  (`pactl subscribe`, `nmcli monitor`, `brightnessctl -m`) or on-demand D-Bus
  getters.
- **Agent tools** must use `@system_tool()`; destructive/privileged tools use
  `@system_tool(approval=True)` and never log or return secrets (sudo
  passwords via `stdin` only). Never call an approval-gated tool from
  another tool.
- **QML:** keep files small (< ~80 lines), `pragma Singleton` /
  `pragma ComponentBehavior: Bound` on line 1, no hardcoded colors outside
  `Theme.qml`, wrap UI strings in `qsTr()` and keep `i18n/{en,de,es}` in
  sync.
- **No dead code:** don't leave commented-out tests, unused QML components,
  or compatibility stubs unless explicitly requested. Don't silently swallow
  exceptions without logging.
- Follow SRP: split new tools/helpers into focused modules rather than
  growing a single file.

## Reporting issues & proposing changes

- Open an issue describing the bug or proposal before large refactors.
- Keep PRs focused; match the existing commit style (short, lowercase
  summaries are common but not required).
- Make sure `uv run pytest`, `uv run ruff check src tests`,
  `uv run ruff format --check src tests`, `uv run basedpyright`, and the
  QML lint all pass locally — that's exactly what CI checks.
