# Project Rules (`dumb_shell`)

Four processes talking over the session D-Bus. Details are in `.claude/skills/<name>/SKILL.md`;
read the matching one before changing that part.

| Skill | Path | Role |
|---|---|---|
| `dumb-ui` | `src/dumb_ui/` | PySide6 + QML desktop shell |
| `dumb-core` | `src/dumb_core/` | AI daemon and agent tools |
| `dumb-system` | `src/dumb_system/` | hardware and window manager daemon |
| `dumb-db` | `src/dumb_db/` | storage daemon |
| `dumb-shared` | `src/shared/` | cross-process contracts |

## Code rules

- Python `>=3.12,<3.14`, modern annotations.
- `PySide6` only in `dumb_ui` (Ruff `TID251`).
- No `@staticmethod` in new code.
- No dead code, commented-out tests, unused QML components or compatibility stubs.
- No silent exception swallowing without logging.

## Running

```bash
uv run dumb-db &
uv run dumb-system &
uv run dumb-core &
uv run dumb-ui
```

If a daemon is down, D-Bus calls block until timeout: `busctl --user list | grep dumbshell`.

Installation: `install.sh`; systemd units, session wrapper and WM configs are in `packing/`.

## Checks

- `make check`: ruff check, ruff format check, basedpyright, qmllint, pytest.
- Targets: `lint`, `format`, `format-check`, `typecheck`, `qmllint`, `test`.
- Tests: fakes in `tests/fake_{db,system,wm}.py`, 5 s timeout, coverage at least 75%.
