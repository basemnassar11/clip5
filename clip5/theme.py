"""The HUD stylesheet and live GNOME color-scheme following.

The HUD paints its own surface, so it cannot rely on the GTK theme alone:
dark and light stylesheets are swapped whenever the desktop scheme changes.
``Gio.Settings`` reports the GNOME ``color-scheme`` preference and
``Gtk.Settings`` supplies the fallback that older desktops expose.
"""

from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gio, GLib, GObject, Gtk

INTERFACE_SCHEMA = "org.gnome.desktop.interface"
COLOR_SCHEME_KEY = "color-scheme"
GTK_THEME_KEY = "gtk-theme"

DARK_THEME_CSS = b"""
window.clip5-hud {
    background-color: #1c1c1f;
    background-image: none;
    border: 1px solid #34343a;
    border-radius: 0;
    color: #f2f2f5;
}

window.clip5-hud.clip5-transparent {
    background-color: transparent;
    background-image: none;
    border: none;
}

window.clip5-hud .clip5-surface {
    background-color: #1c1c1f;
    border: 1px solid #34343a;
    border-radius: 14px;
}

window.clip5-hud .clip5-header {
    background-color: transparent;
}

window.clip5-hud .clip5-title {
    color: #ffffff;
    font-size: 13px;
    font-weight: 700;
}

window.clip5-hud .clip5-count {
    color: #a0a0a8;
    font-size: 12px;
}

window.clip5-hud .clip5-empty {
    color: #b4b4bc;
    font-size: 12px;
}

window.clip5-hud .clip5-section {
    color: #8d8d99;
    font-size: 10px;
    font-weight: 700;
    padding-top: 2px;
}

window.clip5-hud .clip5-card {
    background-color: #242428;
    border: 1px solid #34343a;
    border-radius: 4px;
    padding: 7px 9px;
}

window.clip5-hud .clip5-card:hover {
    background-color: #2e2e34;
    border-color: #4b4b55;
}

window.clip5-hud .clip5-card.clip5-pin {
    background-color: #22303a;
    border-color: #4a7fa8;
}

window.clip5-hud .clip5-card.clip5-pin:hover {
    background-color: #283a46;
    border-color: #5f9ac5;
}

window.clip5-hud .clip5-card-text {
    font-family: monospace;
    font-size: 12px;
    color: #f2f2f5;
}

window.clip5-hud .clip5-copied {
    color: #8ed18e;
    font-size: 11px;
    font-weight: 700;
}

window.clip5-hud .clip5-pause-button {
    background-color: #2e2e34;
    background-image: none;
    border: 1px solid #4b4b55;
    border-radius: 4px;
    color: #f2f2f5;
    font-size: 11px;
    font-weight: 600;
    padding: 1px 8px;
}

window.clip5-hud .clip5-pause-button:hover {
    background-color: #3a3a42;
    border-color: #5f5f6b;
}

window.clip5-hud .clip5-paused-indicator {
    background-color: #4a3a10;
    border-radius: 3px;
    color: #f5c451;
    font-size: 9px;
    font-weight: 700;
    padding: 1px 6px;
}

window.clip5-hud .clip5-paused .clip5-title,
window.clip5-hud .clip5-paused .clip5-count {
    color: #f5c451;
}

window.clip5-hud .clip5-pill {
    background-color: #242428;
    border: 1px solid #34343a;
    border-radius: 6px;
}

window.clip5-hud .clip5-pill:hover {
    background-color: #2e2e34;
    border-color: #5f5f6b;
}

window.clip5-hud .clip5-pill-glyph {
    color: #c9c9d1;
    font-size: 13px;
}

window.clip5-hud .clip5-pill-count {
    color: #f2f2f5;
    font-family: monospace;
    font-size: 12px;
    font-weight: 700;
}

window.clip5-hud .clip5-paused .clip5-pill-count {
    color: #f5c451;
}

window.clip5-hud .clip5-pill-paused {
    color: #f5c451;
    font-size: 10px;
}

window.clip5-hud .clip5-collapse {
    color: #9a9aa6;
    font-size: 10px;
}

window.clip5-hud .clip5-collapse:hover {
    color: #ffffff;
}

window.clip5-hud .clip5-pin-badge {
    color: #7fb3d5;
    font-size: 9px;
    font-weight: 700;
}

window.clip5-hud .clip5-action {
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    color: #9a9aa6;
    font-size: 11px;
    font-weight: 600;
    min-height: 0;
    min-width: 0;
    padding: 1px 5px;
    text-shadow: none;
}

window.clip5-hud .clip5-action:hover {
    background-color: #3a3a42;
    border-radius: 3px;
    color: #ffffff;
}

window.clip5-hud .clip5-delete:hover {
    color: #ff8a8a;
}

window.clip5-hud .clip5-notice {
    color: #e5b567;
    font-size: 11px;
    font-weight: 600;
}

window.clip5-hud separator {
    background-color: #34343a;
    min-height: 1px;
}
"""

LIGHT_THEME_CSS = b"""
window.clip5-hud {
    background-color: #f7f7f9;
    background-image: none;
    border: 1px solid #d5d5dc;
    border-radius: 0;
    color: #1c1c1f;
}

window.clip5-hud.clip5-transparent {
    background-color: transparent;
    background-image: none;
    border: none;
}

window.clip5-hud .clip5-surface {
    background-color: #f7f7f9;
    border: 1px solid #d5d5dc;
    border-radius: 14px;
}

window.clip5-hud .clip5-header {
    background-color: transparent;
}

window.clip5-hud .clip5-title {
    color: #111114;
    font-size: 13px;
    font-weight: 700;
}

window.clip5-hud .clip5-count {
    color: #5f5f69;
    font-size: 12px;
}

window.clip5-hud .clip5-empty {
    color: #4c4c56;
    font-size: 12px;
}

window.clip5-hud .clip5-section {
    color: #6b6b76;
    font-size: 10px;
    font-weight: 700;
    padding-top: 2px;
}

window.clip5-hud .clip5-card {
    background-color: #ffffff;
    border: 1px solid #dedee4;
    border-radius: 4px;
    padding: 7px 9px;
}

window.clip5-hud .clip5-card:hover {
    background-color: #ededf2;
    border-color: #c3c3cd;
}

window.clip5-hud .clip5-card.clip5-pin {
    background-color: #e8f1f8;
    border-color: #8fb8d8;
}

window.clip5-hud .clip5-card.clip5-pin:hover {
    background-color: #dcebf7;
    border-color: #6fa3cc;
}

window.clip5-hud .clip5-card-text {
    font-family: monospace;
    font-size: 12px;
    color: #1c1c1f;
}

window.clip5-hud .clip5-copied {
    color: #1a7f37;
    font-size: 11px;
    font-weight: 700;
}

window.clip5-hud .clip5-pause-button {
    background-color: #ffffff;
    background-image: none;
    border: 1px solid #c3c3cd;
    border-radius: 4px;
    color: #1c1c1f;
    font-size: 11px;
    font-weight: 600;
    padding: 1px 8px;
}

window.clip5-hud .clip5-pause-button:hover {
    background-color: #ededf2;
    border-color: #a8a8b4;
}

window.clip5-hud .clip5-paused-indicator {
    background-color: #fbe9bd;
    border-radius: 3px;
    color: #7a5200;
    font-size: 9px;
    font-weight: 700;
    padding: 1px 6px;
}

window.clip5-hud .clip5-paused .clip5-title,
window.clip5-hud .clip5-paused .clip5-count {
    color: #8a5a00;
}

window.clip5-hud .clip5-pill {
    background-color: #ffffff;
    border: 1px solid #dedee4;
    border-radius: 6px;
}

window.clip5-hud .clip5-pill:hover {
    background-color: #ededf2;
    border-color: #a8a8b4;
}

window.clip5-hud .clip5-pill-glyph {
    color: #4c4c56;
    font-size: 13px;
}

window.clip5-hud .clip5-pill-count {
    color: #1c1c1f;
    font-family: monospace;
    font-size: 12px;
    font-weight: 700;
}

window.clip5-hud .clip5-paused .clip5-pill-count {
    color: #8a5a00;
}

window.clip5-hud .clip5-pill-paused {
    color: #8a5a00;
    font-size: 10px;
}

window.clip5-hud .clip5-collapse {
    color: #5f5f69;
    font-size: 10px;
}

window.clip5-hud .clip5-collapse:hover {
    color: #111114;
}

window.clip5-hud .clip5-pin-badge {
    color: #2f6f9f;
    font-size: 9px;
    font-weight: 700;
}

window.clip5-hud .clip5-action {
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    color: #5f5f69;
    font-size: 11px;
    font-weight: 600;
    min-height: 0;
    min-width: 0;
    padding: 1px 5px;
    text-shadow: none;
}

window.clip5-hud .clip5-action:hover {
    background-color: #dedee6;
    border-radius: 3px;
    color: #111114;
}

window.clip5-hud .clip5-delete:hover {
    color: #c0392b;
}

window.clip5-hud .clip5-notice {
    color: #8a5a00;
    font-size: 11px;
    font-weight: 600;
}

window.clip5-hud separator {
    background-color: #dcdce2;
    min-height: 1px;
}
"""


def prefers_dark(color_scheme: str, gtk_settings: Gtk.Settings | None) -> bool:
    """Map GNOME's color-scheme, then GTK's theme settings, to an appearance."""
    if color_scheme == "prefer-dark":
        return True
    if color_scheme == "prefer-light":
        return False
    if gtk_settings is None:
        return True
    if bool(gtk_settings.get_property("gtk-application-prefer-dark-theme")):
        return True
    theme_name = gtk_settings.get_property("gtk-theme-name") or ""
    return "dark" in str(theme_name).lower()


class ThemeController:
    """Applies the dark or light HUD stylesheet and follows scheme changes."""

    def __init__(self, widget: Gtk.Widget) -> None:
        self._provider = Gtk.CssProvider()
        widget.get_style_context().add_provider(
            self._provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        self._gtk_settings = Gtk.Settings.get_default()
        self._settings: Gio.Settings | None = None
        self._handlers: list[tuple[GObject.Object, int]] = []
        self._dark: bool | None = None
        self._started = False

    @property
    def is_dark(self) -> bool:
        return bool(self._dark)

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        if self._gtk_settings is not None:
            self._connect(self._gtk_settings, "notify::gtk-theme-name")
            self._connect(self._gtk_settings, "notify::gtk-application-prefer-dark-theme")
        try:
            self._settings = Gio.Settings.new(INTERFACE_SCHEMA)
        except GLib.Error:
            self._settings = None
        if self._settings is not None:
            self._connect(self._settings, f"changed::{COLOR_SCHEME_KEY}")
            self._connect(self._settings, f"changed::{GTK_THEME_KEY}")
        self.refresh()

    def stop(self) -> None:
        for source, handler in self._handlers:
            source.disconnect(handler)
        self._handlers.clear()
        self._settings = None
        self._started = False

    def refresh(self) -> None:
        scheme = ""
        if self._settings is not None:
            scheme = self._settings.get_string(COLOR_SCHEME_KEY)
        dark = prefers_dark(scheme, self._gtk_settings)
        if dark == self._dark:
            return
        self._dark = dark
        self._provider.load_from_data(DARK_THEME_CSS if dark else LIGHT_THEME_CSS)

    def _connect(self, source: GObject.Object, signal: str) -> None:
        self._handlers.append((source, source.connect(signal, self._on_setting_changed)))

    def _on_setting_changed(self, *_args: object) -> None:
        self.refresh()
