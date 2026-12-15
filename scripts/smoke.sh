#!/usr/bin/env bash
# Drive the real Clip5 app on this desktop without touching your history.
#
# Usage: scripts/smoke.sh [--seed TEXT]... [--] [clip5 args...]
#
# Starts Clip5 with throwaway XDG dirs and the HUD visible, optionally
# enables the Archive and seeds it with each TEXT (ids 1, 2, ... in order),
# runs `clip5 <args>` against the running instance, then prints its exit
# code, the clipboard (read over X11), a screenshot of the HUD and the
# content-free log, and quits. Needs an XWayland display; the clipboard
# ends up holding whatever the command copied.
set -euo pipefail
cd "$(dirname "$0")/.."

seeds=()
while [ $# -gt 0 ]; do
  case "$1" in
    --seed) seeds+=("$2"); shift 2 ;;
    --) shift; break ;;
    *) break ;;
  esac
done

if gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus \
  --method org.freedesktop.DBus.NameHasOwner io.github.basemnassar11.Clip5 | grep -q true; then
  echo "smoke: Clip5 is already running; quit it first so commands reach the throwaway instance" >&2
  exit 1
fi

work=$(mktemp -d "${TMPDIR:-/tmp}/clip5-smoke.XXXXXX")
export XDG_DATA_HOME="$work/data" XDG_CONFIG_HOME="$work/config" XDG_STATE_HOME="$work/state"
export GDK_BACKEND=x11
log="$XDG_STATE_HOME/clip5/clip5.log"

if [ ${#seeds[@]} -gt 0 ]; then
  mkdir -p "$XDG_CONFIG_HOME/clip5"
  echo '{"archive_enabled": true}' > "$XDG_CONFIG_HOME/clip5/config.json"
  python3 - "$XDG_DATA_HOME/clip5/archive.db" "${seeds[@]}" <<'PY'
import sys
from pathlib import Path
from clip5.archive import Archive
archive = Archive(Path(sys.argv[1]))
for n, text in enumerate(sys.argv[2:], start=1):
    archive.record(text, float(n))
archive.close()
PY
fi

python3 -m clip5 --show >"$work/app.out" 2>&1 &
app=$!
trap 'kill "$app" 2>/dev/null || true' EXIT  # SIGTERM flushes and quits cleanly
for _ in $(seq 50); do grep -q startup "$log" 2>/dev/null && break; sleep 0.1; done
sleep 0.5  # let the HUD map

status=0
[ $# -gt 0 ] && { python3 -m clip5 "$@" || status=$?; }
echo "exit: $status"
sleep 0.3  # let the "Copied!" confirmation render

python3 - <<'PY'
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk
print("clipboard:", repr(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()))
PY

window=$(xwininfo -root -tree | awk '/"Clip5"/ && /380x/ {print $1; exit}')
if [ -n "$window" ]; then
  import -window "$window" "$work/hud.png" && echo "screenshot: $work/hud.png"
else
  echo "screenshot: HUD window not found"
fi

python3 -m clip5 --quit || true
wait "$app" || true
echo "log:"; sed 's/^/  /' "$log"
echo "workdir: $work"
