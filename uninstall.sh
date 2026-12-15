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
LAUNCHER="$BIN_DIR/clip5"
DESKTOP_DIR="$DATA_HOME/applications"
DESKTOP_FILE="$DESKTOP_DIR/$APP_ID.desktop"
ICON_DIR="$DATA_HOME/icons/hicolor/scalable/apps"
SYMBOLIC_DIR="$DATA_HOME/icons/hicolor/symbolic/apps"

purge=0
for argument in "$@"; do
  case "$argument" in
    --purge) purge=1 ;;
    -h|--help)
      cat <<EOF
Usage: ./uninstall.sh [--purge]

Removes the Clip5 application and its desktop integrations.
History, configuration, and logs are preserved unless --purge is used.
EOF
      exit 0
      ;;
    *) printf 'clip5: unknown option: %s\n' "$argument" >&2; exit 2 ;;
  esac
done

if [ -d "$APP_ROOT" ]; then
  if ! PATH="$BIN_DIR:$PATH" PYTHONPATH="$APP_ROOT" python3 -m clip5 --uninstall-autostart >/dev/null 2>&1; then
    printf 'clip5: warning: the autostart entry could not be removed\n' >&2
  fi
  if ! PATH="$BIN_DIR:$PATH" PYTHONPATH="$APP_ROOT" python3 -m clip5 --uninstall-shortcut >/dev/null 2>&1; then
    printf 'clip5: warning: the keybinding could not be removed\n' >&2
  fi
else
  rm -f "$CONFIG_HOME/autostart/$APP_ID.desktop"
fi

rm -f "$LAUNCHER" "$DESKTOP_FILE"
rm -f "$ICON_DIR/$APP_ID.svg" "$SYMBOLIC_DIR/$APP_ID-symbolic.svg"
rm -rf "$DATA_HOME/clip5/app"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true
fi

if [ "$purge" -eq 1 ]; then
  rm -rf "$DATA_HOME/clip5" "$CONFIG_HOME/clip5" "$STATE_HOME/clip5"
  printf 'Removed Clip5, including history, configuration, and logs.\n'
else
  printf 'Removed Clip5. History, configuration, and logs were preserved.\n'
fi
