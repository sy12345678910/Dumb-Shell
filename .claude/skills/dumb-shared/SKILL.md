---
name: dumb-shared
description: Cross-process contracts (src/shared) - Pydantic schemas, SettingsSchema, TopBar layout schema, D-Bus names, data modelling rules. Use when adding or changing a schema, setting, TopBar item, or anything that crosses a process boundary.
---

# shared

Contracts only. Must not import `PySide6` or any service package.

## Modules

| Module | Contents |
|---|---|
| `dbus_service_names.py` | service, path and interface names for Core, Db, System |
| `ipc_schemas.py` | `PromptRequest`, `PromptResponse`, `ProgressPayload`, `ApprovalRequestPayload`, `ChatCreateRequest`, `ChatUpdateRequest` |
| `chat_schemas.py` | `ChatSessionSchema`, `ChatMessageSchema` |
| `memory_schemas.py` | `MemoryEntrySchema` |
| `undo_schemas.py` | `UndoEntrySchema` |
| `system_schemas.py` | `AudioStateSchema`, `WifiNetworkSchema`, `WifiScanResult`, `WifiStatusSchema`, `AppEntrySchema`, `AppsSnapshotSchema` |
| `wm_schemas.py` | `WorkspaceSchema`, `WindowSchema`, `WmEventSchema` |
| `settings_schemas.py` | `SettingsSchema`, `SettingsMemento`, `ACCENT_PRESETS` |
| `snapshot_schemas.py` | `SNAPSHOT_SCHEMAS`: `("ui", "settings")` → `SettingsSchema` |
| `top_bar_schema.py` | `TopBarLayoutSchema`, `VALID_TOP_BAR_ITEMS`, `ZoneName` |
| `dynamic_types.py` | `JsonObject` |

## Data modelling

- Schemas are `BaseModel` with `model_config = ConfigDict(extra="forbid")`.
- Pass typed models internally; serialize only at process, storage and QML boundaries.
- `Any` is confined to `dynamic_types.py`; use `JsonObject` for dynamic dict payloads.
- Do not add new raw-dict payloads or nested JSON strings. `action_json`, `actions_json`
  and `args_json` are legacy.
- Keep session, message and memory schemas separate; no alias classes.
- Timestamps are timezone-aware UTC.

## SettingsSchema

The single source of truth for both UI and agent runtime config.

| Category | Fields |
|---|---|
| interface | `is_dark`, `accent_preset`, `font_scale`, `font_family`, `language` |
| ai | `default_model`, `temperature`, `history_limit`, `max_undo_entries`, `api_provider`, `api_key`, `tool_search_limit` |
| system | `dbus_timeout_seconds` |
| hidden | `accent_color` |

Field metadata drives the generated settings UI:

- `title`, `description`: shown to the user, need translations.
- `json_schema_extra`: `category`, `control`, `order`, `step`, `options`, `hidden`.
- `ge` / `le` set the control range.

Adding a setting:

1. Field with a default, so existing `settings.json` files stay valid.
2. A validator if the values form a closed set.
3. For agent settings, also add it to `AgentRuntimeConfig` and `AgentConfigStore`.

Removing or renaming a field invalidates stored files because of `extra="forbid"`.

`language` is one of `uk`, `en`, `de`, `es`.

## Accent presets

`ACCENT_PRESETS` values are `(light, dark, hover_light, hover_dark)`, consumed by both
Python commands and QML.

## TopBar layout

- Zones: `left`, `center`, `right`, `hidden`.
- Items: `workspaces`, `active_window`, `clock`, `audio`, `wifi`, `brightness`, `terminal`,
  `apps`, `theme`, `settings`, `power`.
- `move_item()` removes the item from every zone before inserting it.
- A new item needs `VALID_TOP_BAR_ITEMS`, a default zone, and a `componentsMap` entry in QML.
