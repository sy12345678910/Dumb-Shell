---
name: dumb-system
description: Hardware and window manager daemon (src/dumb_system) - audio, brightness, Wi-Fi, power, terminal, app launcher, Wayland compositor adapters, undo file backups, org.dumbshell.System D-Bus API. Use when changing anything under src/dumb_system.
---

# dumb-system

Entrypoint `dumb_system.system_endpoint:main`. asyncio only, must not import `PySide6`.

## Layout

```text
src/dumb_system/
├── dbus_api.py        # SystemServer, SystemInterface
├── client.py          # DumbSystemClient (dbus-fast), used by other daemons
├── apps.py            # AppLauncher: .desktop scan and launch
├── undo/              # UndoBlobStorage
├── hardware/
│   ├── manager.py     # SystemManager
│   ├── _proc.py       # run / spawn_detached / spawn_streaming
│   ├── audio.py       # AudioController
│   ├── brightness.py  # BrightnessController
│   ├── power.py       # PowerController
│   ├── terminal.py    # start_terminal
│   └── wifi/          # nmcli, methods, scanner, monitor, actions, service
└── wm/                # compositor adapters, parsers/, icons.py
```

## D-Bus `org.dumbshell.System` (`/org/dumbshell/System`)

- General: `Ping`, `PowerAction`, `StartTerminal`, `GetApps`, `LaunchApp`.
- Audio, brightness: `GetAudioState`, `SetVolume`, `ToggleMute`, `GetBrightness`, `SetBrightness`.
- Wi-Fi: `GetWifiStatus`, `ConnectWifi`, `DisconnectWifi`, `SetWifiRadio`, `RefreshWifi`.
- WM: `GetWorkspaces`, `GetWindows`, `GetActiveWindow`, `GetWindowIcon`, `SwitchWorkspace`,
  `FocusWindow`, `MoveWindowToWorkspace`, `ToggleFullscreen`, `CloseWindow`.
- Undo: `CaptureSnapshot`, `RestoreSnapshot`, `DeleteSnapshotBlob`.
- Signals: `AudioChanged`, `BrightnessChanged`, `WifiChanged`, `WmChanged`.

A new method needs a matching one in `client.py`.

## Rules

- No polling loops. State comes from event streams or on-demand reads; single-shot delays are
  allowed only for debounce and settling.
- All subprocesses go through `hardware/_proc.py`; timed-out processes are killed and reaped.
- Stateful controllers take an `on_change` callback; `SystemManager` fans it out to signals.
- Blocking filesystem work runs in `asyncio.to_thread`.

## Drivers

- Audio: `pactl subscribe` events, `wpctl` for reads and writes, 0.2 s settle.
- Brightness: reads `/sys/class/backlight`, writes with `brightnessctl`, clamped to 5–100.
  Rapid `set()` calls are coalesced. External changes are not monitored.
- Wi-Fi: `nmcli monitor` with 0.35 s debounce; `nmcli.py` is pure parsing;
  1.5 s wakeup delay before rescan after enabling the radio.
- Power: `systemctl` for shutdown, reboot, suspend, hibernate; `loginctl` for logout.
- Terminal: `$TERMINAL`, then a fixed fallback list.

## Apps

- `.desktop` files from XDG, Flatpak and Snap directories; the user directory wins.
- `Hidden` / `NoDisplay` entries are skipped.
- Launch accepts only a validated `desktop_id`, strips `Exec` field codes, uses no shell.

## WM adapters

- Contract: `BaseWmAdapter` in `wm/base_wm.py`, including socket helpers and `listen_events`.
- `create_wm_adapter()` imports only the detected adapter and returns `NullWmAdapter`
  for unknown sessions, never `None`.
- Detection: compositor env vars first, then `XDG_CURRENT_DESKTOP`.

| Adapter | Backend |
|---|---|
| `hyprland.py` | `.socket.sock` JSON IPC, `.socket2.sock` events |
| `sway.py` | i3-ipc binary protocol (`SwayWmAdapter`, `I3WmAdapter`) |
| `niri.py` | `$NIRI_SOCKET` JSON lines and event stream |
| `kwin.py` | `/VirtualDesktopManager` + scripting bridge (`kwin_bridge.py`, `kwin_scripts/`) |

- Window ids are checked before any command is built: digits (Sway, i3, Niri), UUID with or
  without braces (KWin), `0x` hex address (Hyprland). Only an empty id means the active
  window (`ToggleFullscreen`).
- Payload parsing belongs in `wm/parsers/` as pure functions.
- `icons.py` resolves `app_id` to an icon file path; results are cached per process.

## Undo blobs

- Backups in `$XDG_DATA_HOME/dumb_shell/undo_blobs/<entry_id>/backup`.
- `entry_id` is validated against `[A-Za-z0-9_-]+`.
- A file that did not exist before is deleted on restore.
- A folder is restored over anything that cannot be removed first.
