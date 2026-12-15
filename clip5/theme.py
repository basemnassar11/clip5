"""The HUD stylesheet and live GNOME color-scheme following.

The HUD paints its own surface, so it cannot rely on the GTK theme alone:
dark and light stylesheets are swapped whenever the desktop scheme changes,
and Entries follow the desktop's monospace font.
``Gio.Settings`` reports the GNOME ``color-scheme`` preference and
``Gtk.Settings`` supplies the fallback that older desktops expose.
"""

from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")

gi.require_version("Pango", "1.0")

from gi.repository import Gio, GLib, GObject, Gtk, Pango

from .theme_css import DARK, LIGHT, stylesheet

INTERFACE_SCHEMA = "org.gnome.desktop.interface"
COLOR_SCHEME_KEY = "color-scheme"
GTK_THEME_KEY = "gtk-theme"
MONOSPACE_KEY = "monospace-font-name"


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
        # A provider on one style context styles that widget only, never its
        # children; every rule is scoped to window.clip5-hud, so the screen is
        # safe and is the only place the rows can see it.
        Gtk.StyleContext.add_provider_for_screen(
            widget.get_screen(),
            self._provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        self._gtk_settings = Gtk.Settings.get_default()
        self._settings: Gio.Settings | None = None
        self._handlers: list[tuple[GObject.Object, int]] = []
        self._dark: bool | None = None
        self._mono: str | None = None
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
            self._connect(self._settings, f"changed::{MONOSPACE_KEY}")
        self.refresh()

    def stop(self) -> None:
        for source, handler in self._handlers:
            source.disconnect(handler)
        self._handlers.clear()
        self._settings = None
        self._started = False

    def refresh(self) -> None:
        scheme = ""
        mono = ""
        if self._settings is not None:
            scheme = self._settings.get_string(COLOR_SCHEME_KEY)
            mono = Pango.FontDescription.from_string(self._settings.get_string(MONOSPACE_KEY)).get_family() or ""
        dark = prefers_dark(scheme, self._gtk_settings)
        if (dark, mono) == (self._dark, self._mono):
            return
        self._dark, self._mono = dark, mono
        self._provider.load_from_data(stylesheet(DARK if dark else LIGHT, mono))

    def _connect(self, source: GObject.Object, signal: str) -> None:
        self._handlers.append((source, source.connect(signal, self._on_setting_changed)))

    def _on_setting_changed(self, *_args: object) -> None:
        self.refresh()
