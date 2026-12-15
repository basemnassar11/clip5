"""GTK3 clipboard adapters for the CLIPBOARD selection only.

Observation is event-driven: an ``owner-change`` signal starts one bounded,
asynchronous ``request_text`` exchange. Clip5 never polls and never blocks the
UI thread waiting for clipboard content. The short retry sequence covers the
Mutter bridge race where a native Wayland copy is not served on the first
request.
"""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, GLib, Gtk

REQUEST_DELAYS_MS = (0, 100, 300)


def _clipboard_selection() -> Gtk.Clipboard:
    return Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)


class GtkClipboardMonitor:
    """Watches the X11 CLIPBOARD selection through GTK."""

    def __init__(self, clipboard: Gtk.Clipboard | None = None) -> None:
        self._clipboard = clipboard if clipboard is not None else _clipboard_selection()
        self._on_text: Callable[[object], None] | None = None
        self._handler_id: int | None = None
        self._request_serial = 0

    def start(self, on_text: Callable[[object], None]) -> None:
        if self._handler_id is not None:
            return
        self._on_text = on_text
        self._handler_id = self._clipboard.connect("owner-change", self._on_owner_change)

    def stop(self) -> None:
        if self._handler_id is not None:
            self._clipboard.disconnect(self._handler_id)
            self._handler_id = None
        self._request_serial += 1
        self._on_text = None

    def _on_owner_change(self, _clipboard: Gtk.Clipboard, _event: Gdk.EventOwnerChange) -> None:
        self._request_serial += 1
        self._request_text(self._request_serial, 0)

    def _request_text(self, serial: int, attempt: int) -> bool:
        if serial != self._request_serial or self._on_text is None:
            return GLib.SOURCE_REMOVE
        self._clipboard.request_text(self._on_text_received, (serial, attempt))
        return GLib.SOURCE_REMOVE

    def _on_text_received(
        self,
        _clipboard: Gtk.Clipboard,
        text: str | None,
        user_data: tuple[int, int],
    ) -> None:
        serial, attempt = user_data
        if serial != self._request_serial or self._on_text is None:
            return
        if text is None and attempt + 1 < len(REQUEST_DELAYS_MS):
            GLib.timeout_add(
                REQUEST_DELAYS_MS[attempt + 1],
                self._request_text,
                serial,
                attempt + 1,
            )
            return
        self._on_text(text)


class GtkClipboardWriter:
    """Owns the X11 CLIPBOARD selection when Clip5 performs a Copy-back."""

    def __init__(self, clipboard: Gtk.Clipboard | None = None) -> None:
        self._clipboard = clipboard if clipboard is not None else _clipboard_selection()

    def write_text(self, text: str) -> None:
        self._clipboard.set_text(text, -1)
