"""The floating Clip5 HUD window.

The HUD is an undecorated GTK3 X11 window kept above normal windows, visible
on every workspace, and hidden from the taskbar and the window switcher. Its
chrome is deliberately opaque: rounded transparent corners need a correctly
configured RGBA visual, and a square opaque frame cannot leak black corner
artifacts under XWayland.
"""

from __future__ import annotations

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, GLib, Gtk

from . import constants

HUD_CSS = b"""
window.clip5-hud {
    background-color: #1c1c1f;
    background-image: none;
    border: 1px solid #34343a;
    border-radius: 0;
    color: #f2f2f5;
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

window.clip5-hud separator {
    background-color: #34343a;
    min-height: 1px;
}
"""


class HudWindow(Gtk.Window):
    """Compact, frameless, always-on-top clipboard HUD shell."""

    def __init__(self, application: Gtk.Application | None = None) -> None:
        super().__init__(
            title=constants.APP_NAME,
            type=Gtk.WindowType.TOPLEVEL,
            application=application,
        )
        self._placed = False
        self._configure_window()
        self._install_style()
        self.add(self._build_content())
        self.connect("map-event", self._on_map_event)

    def _configure_window(self) -> None:
        self.set_default_size(constants.HUD_WIDTH, -1)
        self.set_resizable(False)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.stick()
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_accept_focus(True)
        self.set_focus_on_map(False)
        self.get_style_context().add_class("clip5-hud")

    def _install_style(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_data(HUD_CSS)
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen,
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

    def _build_content(self) -> Gtk.Widget:
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        content.set_border_width(14)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label=constants.APP_NAME, xalign=0.0)
        title.get_style_context().add_class("clip5-title")
        count = Gtk.Label(label="0 entries", xalign=1.0)
        count.set_hexpand(True)
        count.get_style_context().add_class("clip5-count")
        header.pack_start(title, False, False, 0)
        header.pack_start(count, False, False, 0)

        empty_state = Gtk.Label(
            label="No entries yet.\nCopy text and it will appear here.",
            xalign=0.0,
            yalign=0.0,
        )
        empty_state.set_line_wrap(True)
        empty_state.get_style_context().add_class("clip5-empty")

        content.pack_start(header, False, False, 0)
        content.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 0)
        content.pack_start(empty_state, False, False, 0)
        return content

    def show_hud(self) -> None:
        """Show the HUD and place it, first run only, at the workarea corner."""
        self.show_all()
        self.present()
        self._place_if_needed()

    def _on_map_event(self, _window: Gdk.Window, _event: Gdk.Event) -> bool:
        GLib.idle_add(self._place_if_needed)
        return False

    def _place_if_needed(self) -> bool:
        if self._placed:
            return GLib.SOURCE_REMOVE

        display = Gdk.Display.get_default()
        if display is None:
            return GLib.SOURCE_REMOVE

        monitor = display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None:
            return GLib.SOURCE_REMOVE

        width, height = self.get_size()
        if width <= 1 or height <= 1:
            return GLib.SOURCE_REMOVE

        workarea = monitor.get_workarea()
        x = workarea.x + workarea.width - width - constants.HUD_MARGIN
        y = workarea.y + workarea.height - height - constants.HUD_MARGIN
        self.move(max(workarea.x, x), max(workarea.y, y))
        self._placed = True
        return GLib.SOURCE_REMOVE
