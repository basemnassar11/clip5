"""Force and validate the X11 GDK backend before GTK initializes.

Clip5 runs as a GTK3 client on XWayland: native Wayland ignores
Always-on-top and cannot observe background clipboard changes without a
GNOME Shell extension. The backend must be settled before ``Gtk.init`` so
GTK never falls back to Wayland silently.
"""

from __future__ import annotations

import os
from collections.abc import MutableMapping

X11_BACKEND = "x11"
BACKEND_ENV = "GDK_BACKEND"
DISPLAY_ENV = "DISPLAY"


class BackendError(RuntimeError):
    """Clip5 cannot run on the X11 GDK backend in this environment."""

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


def _requested_backends(environ: MutableMapping[str, str]) -> list[str]:
    return [part.strip().lower() for part in environ.get(BACKEND_ENV, "").split(",") if part.strip()]


def validate_backend(environ: MutableMapping[str, str] | None = None) -> None:
    """Refuse native Wayland or a missing display, then force the X11 backend."""
    env = os.environ if environ is None else environ

    requested = _requested_backends(env)
    if requested and X11_BACKEND not in requested:
        requested_value = env.get(BACKEND_ENV, "")
        raise BackendError(
            f"native Wayland is not supported (GDK_BACKEND={requested_value}). "
            "Clip5 runs on the X11 GDK backend through XWayland so its HUD can stay "
            "above other windows and follow the clipboard. "
            "Unset GDK_BACKEND or set GDK_BACKEND=x11 and start Clip5 again.",
            reason="native-wayland",
        )

    if not env.get(DISPLAY_ENV, "").strip():
        raise BackendError(
            "no X11 display found (DISPLAY is unset). "
            "Clip5 needs XWayland for its Always-on-top HUD. Start it from an Ubuntu "
            "GNOME session with XWayland enabled, or set DISPLAY to the XWayland "
            "display (usually :0).",
            reason="no-display",
        )

    env[BACKEND_ENV] = X11_BACKEND
