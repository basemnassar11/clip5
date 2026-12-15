#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_ID="io.github.basemnassar11.Clip5"
PREFIX="${PREFIX:-$HOME/.local}"
BIN_DIR="$PREFIX/bin"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
APP_ROOT="$DATA_HOME/clip5/app"
PKG_DIR="$APP_ROOT/clip5"
LAUNCHER="$BIN_DIR/clip5"
DESKTOP_DIR="$DATA_HOME/applications"
DESKTOP_FILE="$DESKTOP_DIR/$APP_ID.desktop"
ICON_DIR="$DATA_HOME/icons/hicolor/scalable/apps"
SYMBOLIC_DIR="$DATA_HOME/icons/hicolor/symbolic/apps"

install_autostart=0
install_shortcut=0

usage() {
  cat <<EOF
Usage: ./install.sh [--autostart] [--shortcut]

Installs Clip5 for the current user. No sudo is required.
  --autostart   also start Clip5 at login
  --shortcut    also install the opt-in Super+Shift+V keybinding
EOF
}

for argument in "$@"; do
  case "$argument" in
    --autostart) install_autostart=1 ;;
    --shortcut) install_shortcut=1 ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'clip5: unknown option: %s\n' "$argument" >&2; usage >&2; exit 2 ;;
  esac
done

if ! command -v python3 >/dev/null 2>&1; then
  printf 'clip5: python3 is required\n' >&2
  exit 1
fi

if ! python3 -c 'import gi; gi.require_version("Gtk", "3.0")' >/dev/null 2>&1; then
  printf 'clip5: warning: PyGObject/GTK3 is not available; the installed app will not start\n' >&2
fi

mkdir -p "$APP_ROOT" "$BIN_DIR" "$DESKTOP_DIR" "$ICON_DIR" "$SYMBOLIC_DIR"

rm -rf "$PKG_DIR"
cp -a "$SCRIPT_DIR/clip5" "$PKG_DIR"
find "$PKG_DIR" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$PKG_DIR" -name '*.pyc' -delete

cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
export GDK_BACKEND=x11
export PYTHONPATH="$APP_ROOT\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m clip5 "\$@"
EOF
chmod 755 "$LAUNCHER"

install -m 644 "$SCRIPT_DIR/data/$APP_ID.svg" "$ICON_DIR/$APP_ID.svg"
install -m 644 "$SCRIPT_DIR/data/$APP_ID-symbolic.svg" "$SYMBOLIC_DIR/$APP_ID-symbolic.svg"

python3 - "$SCRIPT_DIR/data/$APP_ID.desktop.in" "$DESKTOP_FILE" "$LAUNCHER" <<'PY'
import sys

template_path, desktop_path, executable = sys.argv[1:4]
with open(template_path, encoding="utf-8") as handle:
    content = handle.read().replace("@EXEC@", executable)
with open(desktop_path, "w", encoding="utf-8") as handle:
    handle.write(content)
PY
chmod 644 "$DESKTOP_FILE"

if command -v desktop-file-validate >/dev/null 2>&1; then
  desktop-file-validate "$DESKTOP_FILE"
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true
fi

if [ "$install_autostart" -eq 1 ]; then
  if ! PATH="$BIN_DIR:$PATH" PYTHONPATH="$APP_ROOT" python3 -m clip5 --install-autostart; then
    printf 'clip5: warning: the autostart entry could not be installed\n' >&2
  fi
fi

if [ "$install_shortcut" -eq 1 ]; then
  if ! PATH="$BIN_DIR:$PATH" PYTHONPATH="$APP_ROOT" python3 -m clip5 --install-shortcut; then
    printf 'clip5: warning: the keybinding could not be installed\n' >&2
  fi
fi

printf 'Installed Clip5.\n'
printf '  Launcher: %s\n' "$LAUNCHER"
printf '  Desktop:  %s\n' "$DESKTOP_FILE"
printf '  App:      %s\n' "$PKG_DIR"
printf 'Launch Clip5 from the App Grid or run %s\n' "$LAUNCHER"
