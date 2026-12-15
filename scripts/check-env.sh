#!/usr/bin/env bash
# Read-only preflight for the Clip5 platform canary.
set -u
cd "$(dirname "$0")/.."

fail=0
pass() { printf 'PASS %s\n' "$*"; }
fail_msg() { printf 'FAIL %s\n' "$*"; fail=1; }
warn() { printf 'WARN %s\n' "$*"; }

session="${XDG_SESSION_TYPE:-unknown}"
printf 'INFO session=%s display=%s wayland_display=%s\n' \
  "$session" "${DISPLAY:-unset}" "${WAYLAND_DISPLAY:-unset}"

if [ "$session" = "wayland" ]; then
  pass "Wayland session"
else
  warn "session is not Wayland; the X11 path may still work"
fi

if [ -n "${DISPLAY:-}" ]; then
  pass "X11/XWayland DISPLAY is set"
else
  fail_msg "DISPLAY is unset; Clip5 needs XWayland"
fi

if [ -n "${WAYLAND_DISPLAY:-}" ]; then
  pass "Wayland display is available for the bridge canary"
else
  warn "WAYLAND_DISPLAY is unset; the Wayland side of the canary cannot run"
fi

backend="${GDK_BACKEND:-}"
case ",$backend," in
  *,wayland,*)
    if [[ ",$backend," == *,x11,* ]]; then
      pass "GDK_BACKEND includes x11"
    else
      fail_msg "GDK_BACKEND=$backend requests native Wayland"
    fi
    ;;
  *)
    pass "GDK_BACKEND does not force native Wayland"
    ;;
esac

for command_name in python3 wl-copy wl-paste gsettings; do
  if command -v "$command_name" >/dev/null 2>&1; then
    pass "command $command_name"
  else
    fail_msg "missing command $command_name"
  fi
done

if command -v gnome-extensions >/dev/null 2>&1; then
  if gnome-extensions list --enabled 2>/dev/null | grep -Fqx 'ubuntu-appindicators@ubuntu.com'; then
    pass "Ubuntu AppIndicator extension enabled"
  else
    fail_msg "Ubuntu AppIndicator extension is not enabled"
  fi
else
  warn "gnome-extensions is unavailable; cannot check the AppIndicator extension"
fi

if gsettings list-schemas 2>/dev/null | grep -Fqx 'org.gnome.settings-daemon.plugins.media-keys'; then
  pass "GSettings media-keys schema"
else
  fail_msg "missing GSettings media-keys schema"
fi

if gsettings list-keys \
  'org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/clip5-canary/' \
  >/dev/null 2>&1; then
  pass "GSettings custom-keybinding schema"
else
  fail_msg "missing GSettings custom-keybinding schema"
fi

if python3 scripts/check_env.py; then
  pass "GTK3/X11 display, monitor, and indicator checks"
else
  fail_msg "GTK3/X11 display, monitor, or indicator check failed"
fi

if [ "$fail" -ne 0 ]; then
  echo "RESULT: FAIL"
  exit 1
fi

echo "RESULT: PASS"
