"""Gtk.Application wiring for the Clip5 HUD."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gio, GLib, Gtk

from . import constants
from .window import HudWindow


class Clip5Application(Gtk.Application):
    """Owns the HUD window and the GTK main loop."""

    def __init__(self) -> None:
        super().__init__(
            application_id=constants.APP_ID,
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self._window: HudWindow | None = None

    def do_startup(self) -> None:  # noqa: N802 - GTK vfunc name
        Gtk.Application.do_startup(self)
        GLib.set_prgname("clip5")
        GLib.set_application_name(constants.APP_NAME)
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)

    def do_activate(self) -> None:  # noqa: N802 - GTK vfunc name
        if self._window is None:
            self._window = HudWindow(application=self)
        self._window.show_hud()
