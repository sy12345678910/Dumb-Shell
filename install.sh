#!/usr/bin/env bash
set -euo pipefail

# Dumb Shell installer:
# 1. Installs dumb-db, dumb-core, dumb-system, dumb-ui into ~/.local/bin via `uv tool install`.
# 2. Installs & enables systemd --user daemons (dumb_db, dumb_core, dumb_system).
# 3. Installs a Wayland session wrapper + /usr/share/wayland-sessions/dumb-shell.desktop.
#
# Usage:
#   ./install.sh          # full install (prompts for sudo for wayland-sessions)
#   ./install.sh --no-dm  # skip installing /usr/share/wayland-sessions/dumb-shell.desktop

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_BIN="${XDG_BIN_HOME:-$HOME/.local/bin}"
SYSTEMD_USER_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SESSION_WRAPPER="$LOCAL_BIN/dumb-shell-session"
WAYLAND_SESSIONS_DIR="/usr/share/wayland-sessions"
DESKTOP_ENTRY="$WAYLAND_SESSIONS_DIR/dumb-shell.desktop"
SERVICES=(dumb_db.service dumb_core.service dumb_system.service)

INSTALL_DM=true
for arg in "$@"; do
    case "$arg" in
        --no-dm) INSTALL_DM=false ;;
        -h|--help)
            sed -n '3,11p' "$0"
            exit 0
            ;;
        *)
            echo "Невідомий аргумент: $arg" >&2
            exit 1
            ;;
    esac
done

log() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[!]\033[0m %s\n' "$*" >&2; }

for cmd in uv systemctl; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "Помилка: команда '$cmd' не знайдена. Встановіть її та повторіть спробу." >&2
        exit 1
    fi
done

log "Створення директорій..."
mkdir -p "$LOCAL_BIN" "$SYSTEMD_USER_DIR" \
    "${XDG_DATA_HOME:-$HOME/.local/share}/dumb_shell" \
    "${XDG_CONFIG_HOME:-$HOME/.config}/dumb_shell"

log "Встановлення пакету dumb-shell у $LOCAL_BIN через uv tool..."
uv tool install --force "$REPO_DIR"

for bin_name in dumb-db dumb-core dumb-system dumb-ui; do
    if [[ ! -x "$LOCAL_BIN/$bin_name" ]]; then
        warn "Очікуваний бінарник $LOCAL_BIN/$bin_name не знайдено після встановлення."
    fi
done

if [[ ":$PATH:" != *":$LOCAL_BIN:"* ]]; then
    warn "$LOCAL_BIN відсутній у \$PATH — додайте його у ~/.profile або ~/.bashrc."
fi

log "Встановлення systemd user-сервісів у $SYSTEMD_USER_DIR..."
for svc in "${SERVICES[@]}"; do
    src="$REPO_DIR/systemd_configs/$svc"
    if [[ ! -f "$src" ]]; then
        echo "Помилка: файл $src не знайдено." >&2
        exit 1
    fi
    install -m 644 "$src" "$SYSTEMD_USER_DIR/$svc"
done

log "Активація systemd user-сервісів..."
systemctl --user daemon-reload
systemctl --user enable "${SERVICES[@]}"
if systemctl --user start "${SERVICES[@]}" 2>/dev/null; then
    log "Сервіси запущено."
else
    warn "Не вдалося запустити сервіси зараз (можливо, немає активної user-сесії). Вони стартують при наступному вході."
fi

log "Створення wrapper-скрипта сесії: $SESSION_WRAPPER"
cat >"$SESSION_WRAPPER" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

export PATH="${XDG_BIN_HOME:-$HOME/.local/bin}:$PATH"

# Pick the first installed supported Wayland compositor.
COMPOSITOR=""
for candidate in Hyprland sway niri; do
    if command -v "$candidate" >/dev/null 2>&1; then
        COMPOSITOR="$candidate"
        break
    fi
done

if [[ -z "$COMPOSITOR" ]]; then
    echo "dumb-shell-session: не знайдено підтримуваного Wayland-композитора (Hyprland, sway, niri)." >&2
    exit 1
fi

# Start dumb-ui slightly after the compositor brings up the Wayland socket.
(
    sleep 1
    exec dumb-ui
) &
UI_PID=$!

cleanup() {
    kill "$UI_PID" 2>/dev/null || true
}
trap cleanup EXIT

"$COMPOSITOR"
EOF
chmod 755 "$SESSION_WRAPPER"

if [[ "$INSTALL_DM" == true ]]; then
    log "Реєстрація сесії у менеджері входу ($DESKTOP_ENTRY)..."
    TMP_DESKTOP="$(mktemp)"
    cat >"$TMP_DESKTOP" <<EOF
[Desktop Entry]
Name=Dumb Shell
Comment=AI-driven Wayland shell powered by QML and Pydantic AI
Exec=$SESSION_WRAPPER
Type=Application
DesktopNames=DumbShell
EOF
    if command -v sudo >/dev/null 2>&1; then
        sudo install -Dm644 "$TMP_DESKTOP" "$DESKTOP_ENTRY"
    else
        install -Dm644 "$TMP_DESKTOP" "$DESKTOP_ENTRY"
    fi
    rm -f "$TMP_DESKTOP"
else
    log "Пропущено встановлення $DESKTOP_ENTRY (--no-dm)."
fi

log "Готово!"
echo "  • Перевірити сервіси: systemctl --user status dumb_db dumb_core dumb_system"
echo "  • Перевірити D-Bus:   busctl --user list | grep dumbshell"
echo "  • Перезапустити UI:   dumb-ui"
if [[ "$INSTALL_DM" == true ]]; then
    echo "  • У менеджері входу (GDM/SDDM) оберіть сесію 'Dumb Shell'."
fi
