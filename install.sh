#!/usr/bin/env bash
set -euo pipefail

# Dumb Shell turnkey installer
# Usage:
#   ./install.sh                # full install (deps, package, systemd, WM, DM)
#   ./install.sh --no-deps      # skip installing system packages (pacman)
#   ./install.sh --no-dm        # skip /usr/share/wayland-sessions/dumb-shell.desktop
#   ./install.sh --no-wm-config # skip adding source/include to Hyprland/Sway configs

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_DIR="$REPO_DIR/packing"
LOCAL_BIN="${XDG_BIN_HOME:-$HOME/.local/bin}"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/dumb_shell"
SYSTEMD_USER_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SESSION_WRAPPER="$LOCAL_BIN/dumb-shell-session"
DESKTOP_ENTRY="/usr/share/wayland-sessions/dumb-shell.desktop"
SERVICES=(dumb_db.service dumb_core.service dumb_system.service dumb_ui.service)

ARCH_PACKAGES=(
    git
    uv
    dbus
    pipewire
    pipewire-pulse
    wireplumber
    networkmanager
    brightnessctl
    mesa
    qt6-wayland
    qt6-svg
    layer-shell-qt
    python-pyside6
    python-pydantic
    python-dbus-fast
    python-aiosqlite
    xdg-desktop-portal
    adwaita-icon-theme
    noto-fonts
    ttf-jetbrains-mono
)

INSTALL_DEPS=true
INSTALL_DM=true
CONFIGURE_WM=true

for arg in "$@"; do
    case "$arg" in
        --no-deps) INSTALL_DEPS=false ;;
        --no-dm) INSTALL_DM=false ;;
        --no-wm-config) CONFIGURE_WM=false ;;
        -h|--help)
            sed -n '3,9p' "$0"
            exit 0
            ;;
        *) echo "Невідомий аргумент: $arg" >&2; exit 1 ;;
    esac
done

log() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[!]\033[0m %s\n' "$*" >&2; }

if [[ "$INSTALL_DEPS" == true ]]; then
    if command -v pacman >/dev/null 2>&1; then
        log "Встановлення системних пакунків (Arch Linux)..."
        if command -v sudo >/dev/null 2>&1; then
            sudo pacman -S --needed --noconfirm "${ARCH_PACKAGES[@]}"
        else
            pacman -S --needed --noconfirm "${ARCH_PACKAGES[@]}"
        fi
    else
        warn "pacman не знайдено — пропущено автовстановлення системних пакунків."
        warn "Переконайтеся, що встановлено: uv, dbus, pipewire-pulse, wireplumber, nmcli, brightnessctl, qt6-wayland, qt6-svg, layer-shell-qt."
    fi
fi

for cmd in uv systemctl; do
    command -v "$cmd" >/dev/null 2>&1 || { echo "Помилка: '$cmd' не знайдено." >&2; exit 1; }
done

log "Створення директорій та встановлення пакету..."
mkdir -p "$LOCAL_BIN" "$CONFIG_DIR" "$SYSTEMD_USER_DIR" \
    "${XDG_DATA_HOME:-$HOME/.local/share}/dumb_shell"
uv tool install --force "$REPO_DIR"

# dumb-ui runs on system Python (see dumb_ui.service): its PySide6 must be present.
if ! /usr/bin/python3 -c "import PySide6, pydantic, dbus_fast, aiosqlite" 2>/dev/null; then
    warn "/usr/bin/python3 не бачить PySide6/pydantic/dbus_fast/aiosqlite — shell-режим не запуститься."
fi

if [[ ":$PATH:" != *":$LOCAL_BIN:"* ]]; then
    warn "$LOCAL_BIN відсутній у \$PATH — додайте його у ~/.profile або ~/.bashrc."
fi

log "Встановлення systemd user-сервісів..."
for svc in "${SERVICES[@]}"; do
    src="$PKG_DIR/systemd_configs/$svc"
    if [[ ! -f "$src" ]]; then
        echo "Помилка: файл $src не знайдено." >&2
        exit 1
    fi
    sed "s|@REPO_SRC@|$REPO_DIR/src|g" "$src" >"$SYSTEMD_USER_DIR/$svc"
done

systemctl --user daemon-reload
# The units are never enabled: that would start the shell in every graphical session.
# The session wrapper and the WM configs start them. Earlier installs did enable them.
systemctl --user disable "${SERVICES[@]}" 2>/dev/null || true
# Picks up the new version where the shell is already running, and starts nothing elsewhere.
systemctl --user try-restart "${SERVICES[@]}" 2>/dev/null || \
    warn "Не вдалося перезапустити сервіси: перезайдіть у сесію Dumb Shell."

if [[ "$CONFIGURE_WM" == true ]]; then
    if command -v Hyprland >/dev/null 2>&1; then
        install -Dm644 "$PKG_DIR/wm/hyprland.conf" "$CONFIG_DIR/hyprland.conf"
        HYPR_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprland.conf"
        mkdir -p "$(dirname "$HYPR_CONF")" && touch "$HYPR_CONF"
        SOURCE_LINE="source = $CONFIG_DIR/hyprland.conf"
        grep -Fqx "$SOURCE_LINE" "$HYPR_CONF" || printf '\n%s\n' "$SOURCE_LINE" >>"$HYPR_CONF"
        log "Підключено $CONFIG_DIR/hyprland.conf"
    fi

    if command -v sway >/dev/null 2>&1; then
        install -Dm644 "$PKG_DIR/wm/sway.conf" "$CONFIG_DIR/sway.conf"
        SWAY_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/sway/config"
        mkdir -p "$(dirname "$SWAY_CONF")"
        [[ ! -f "$SWAY_CONF" && -f /etc/sway/config ]] && cp /etc/sway/config "$SWAY_CONF"
        touch "$SWAY_CONF"
        INCLUDE_LINE="include $CONFIG_DIR/sway.conf"
        grep -Fqx "$INCLUDE_LINE" "$SWAY_CONF" || printf '\n%s\n' "$INCLUDE_LINE" >>"$SWAY_CONF"
        log "Підключено $CONFIG_DIR/sway.conf"
    fi
fi

log "Встановлення враппера сесії..."
sed "s|@REPO_SRC@|$REPO_DIR/src|g" "$PKG_DIR/wayland/dumb-shell-session" >"$SESSION_WRAPPER"
chmod 755 "$SESSION_WRAPPER"

if [[ "$INSTALL_DM" == true ]]; then
    log "Реєстрація сесії у менеджері входу ($DESKTOP_ENTRY)..."
    TMP_DESKTOP="$(mktemp)"
    sed "s|@SESSION_WRAPPER@|$SESSION_WRAPPER|g" "$PKG_DIR/wayland/dumb-shell.desktop" >"$TMP_DESKTOP"
    if command -v sudo >/dev/null 2>&1; then
        sudo install -Dm644 "$TMP_DESKTOP" "$DESKTOP_ENTRY"
    else
        install -Dm644 "$TMP_DESKTOP" "$DESKTOP_ENTRY"
    fi
    rm -f "$TMP_DESKTOP"
fi

log "Готово! Оберіть сесію 'Dumb Shell' на екрані входу."
