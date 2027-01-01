---
name: dumb-db
description: Storage daemon (src/dumb_db) - SQLite chats, messages, memories, undo history, settings snapshots, TopBar.json, org.dumbshell.Db D-Bus API and DumbDbClient. Use when changing persistence or anything under src/dumb_db.
---

# dumb-db

Entrypoint `dumb_db.db_endpoint:main`. Must not import `PySide6`.

The only process that reads or writes persisted data. Others use `DumbDbClient`.
Exception: undo file backups belong to `dumb-system`.

## Layout

```text
src/dumb_db/
├── dbus_api.py    # DbServer, DbInterface
├── client.py      # DumbDbClient (dbus-fast)
├── topbar.py      # TopBarRepository, TopBarStorageFacade
├── chat_db/       # DatabaseConnection, repositories, ChatUnitOfWork, ChatStorageFacade
└── snapshots/     # SnapshotRepository, SnapshotStorageFacade
```

## D-Bus `org.dumbshell.Db` (`/org/dumbshell/Db`)

- `Ping`
- Chats: `CreateChat`, `GetChat`, `ListChats`, `UpdateChat`, `DeleteChat`, `ChatExists`.
- Messages: `AddMessage`, `GetMessages`.
- `ListChats(limit, offset)` and `GetMessages(session_id, limit, offset)` are paged: a negative
  limit means all. Chats are ordered by last update; the message offset skips the newest ones, and
  a page is returned in chronological order. `DumbDbClient` defaults to all.
- Memory: `AddMemory`, `ListMemories`, `DeleteMemory`.
- Undo: `AddUndoEntry`, `ListUndoEntries`, `MarkUndoReverted`, `ClearUndoHistory`.
- Snapshots: `GetSnapshot`, `SaveSnapshot`, `DeleteSnapshot`, `SaveSettings`, `LoadSettings`.
- TopBar: `GetTopBarLayout`, `SaveTopBarLayout`, `MoveTopBarItem`.

A new method needs a matching one in `client.py`.

## SQLite

- File: `$XDG_DATA_HOME/dumb_shell/chat.db` (default `~/.local/share`).
- `aiosqlite`, WAL, `foreign_keys = ON`, `synchronous = NORMAL`.
- Schema lives in `MIGRATIONS` in `chat_db/connection.py`, versioned by `PRAGMA user_version`.
  To change it, append a migration; never edit a released one. A database newer than the
  code is refused.

| Table | Notes |
|---|---|
| `chats` | unique `session_id` |
| `messages` | FK to `chats.session_id`, `ON DELETE CASCADE`, indexed by session |
| `memories` | `session_id` is informational, no FK |
| `undo_history` | text primary key, `restore_payload_json` |

- One `messages` table for all chats; no per-session tables.
- Access path: repository → `ChatUnitOfWork` (commit/rollback) → `ChatStorageFacade`.
- `DbInterface` keeps one shared facade and connection, serialized by `_db_lock`.
  Tests inject `chat_storage_factory` to get a facade per call.
- `add_message` creates the chat if it does not exist and updates its `updated_at`.
- `add_undo_entry` keeps `max_entries` reversible and `max_entries` audit entries, counted
  separately, and returns evicted ids, so the caller can delete their blobs. `clear_undo_history` returns ids for the same reason.

## Snapshots

- File: `$XDG_CONFIG_HOME/dumb_shell/<name>.json` (default `~/.config`).
- Written atomically (temp file + `os.replace`) with mode `0600`, because settings hold the API key.
- Only keys registered in `SNAPSHOT_SCHEMAS` are accepted; the only owner is `ui`.
- Invalid stored data reads as missing; an invalid payload is not saved.
- `LoadSettings` returns schema defaults when there is no valid file.

## TopBar layout

- File: `$XDG_CONFIG_HOME/dumb_shell/TopBar.json`.
- Validated by `TopBarLayoutSchema`; defaults are persisted when missing or invalid.
- `MoveTopBarItem`: `index = -1` appends.
