#!/usr/bin/env bash
# Typecheck clip5/ with pyright against GTK3 PyGObject stubs.
# The first run builds .venv-typecheck/ (system site-packages, for gi and cairo).
set -euo pipefail
cd "$(dirname "$0")/.."
venv=.venv-typecheck
if [ ! -x "$venv/bin/pyright" ]; then
  python3 -m venv --system-site-packages "$venv"
  "$venv/bin/pip" install -q setuptools wheel pyright
  # The wheel ships GTK4 stubs; build from source for GTK3, reusing the system pycairo.
  PYGOBJECT_STUB_CONFIG=Gtk3,Gdk3 "$venv/bin/pip" install -q --no-deps --no-binary pygobject-stubs \
    --no-build-isolation --no-cache-dir pygobject-stubs
fi
exec "$venv/bin/pyright" --pythonpath "$venv/bin/python" "$@"
