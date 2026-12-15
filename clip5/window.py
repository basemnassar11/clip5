"""The floating Clip5 HUD window.

The HUD is an undecorated GTK3 X11 window kept above normal windows, visible
on every workspace, and hidden from the taskbar and the window switcher. Its
chrome is deliberately opaque: rounded transparent corners need a correctly
configured RGBA visual, and a square opaque frame cannot leak black corner
artifacts under XWayland.
"""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, GLib, Gtk

from . import constants
from .hud import HudView
from .models import HUDState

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

window.clip5-hud .clip5-card.clip5-pin {
    background-color: #22303a;
    border-color: #4a7fa8;
}

window.clip5-hud .clip5-card:hover {
    background-color: #2e2e34;
    border-color: #4b4b55;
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

window.clip5-hud .clip5-pin-badge {
    color: #7fb3d5;
    font-size: 9px;
    font-weight: 700;
}

window.clip5-hud .clip5-copied {
    color: #8ed18e;
    font-size: 11px;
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


class HudWindow(Gtk.Window):
    """Compact, frameless, always-on-top clipboard HUD shell."""

    def __init__(
        self,
        application: Gtk.Application | None = None,
        on_copy_back: Callable[[str], None] | None = None,
        *,
        on_pin: Callable[[str], bool] | None = None,
        on_unpin: Callable[[str], bool] | None = None,
        on_delete: Callable[[str], bool] | None = None,
        on_clear_all: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(
            title=constants.APP_NAME,
            type=Gtk.WindowType.TOPLEVEL,
            application=application,
        )
        self._placed = False
        self._clamp_source: int | None = None
        self._on_copy_back = on_copy_back if on_copy_back is not None else self._ignore_copy_back
        self._view = HudView(
            self._on_copy_back,
            on_pin=on_pin,
            on_unpin=on_unpin,
            on_delete=on_delete,
            on_clear_all=on_clear_all,
        )
        self._configure_window()
        self._install_style()
        self.add(self._view)
        self.connect("map-event", self._on_map_event)
        self.connect("size-allocate", self._on_size_allocate)

    @staticmethod
    def _ignore_copy_back(_text: str) -> None:
        return None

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

    def render(self, state: HUDState) -> None:
        """Render a snapshot and keep the resized HUD on screen."""
        self._view.render(state)
        self._schedule_clamp()

    def show_hud(self) -> None:
        """Show the HUD and place it, first run only, at the workarea corner."""
        self.show_all()
        self.present()
        self._place_if_needed()

    def _on_map_event(self, _window: Gdk.Window, _event: Gdk.Event) -> bool:
        GLib.idle_add(self._place_if_needed)
        return False

    def _on_size_allocate(self, _widget: Gtk.Widget, _allocation: Gdk.Rectangle) -> None:
        if self._placed:
            self._schedule_clamp()

    def _schedule_clamp(self) -> None:
        if self._clamp_source is not None:
            return
        self._clamp_source = GLib.idle_add(self._clamp_on_screen)

    def _clamp_on_screen(self) -> bool:
        self._clamp_source = None
        window = self.get_window()
        if window is None:
            return GLib.SOURCE_REMOVE

        display = window.get_display()
        monitor = display.get_monitor_at_window(window)
        if monitor is None:
            monitor = display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None:
            return GLib.SOURCE_REMOVE

        width, height = self.get_size()
        if width <= 1 or height <= 1:
            return GLib.SOURCE_REMOVE

        x, y = self.get_position()
        workarea = monitor.get_workarea()
        new_x = min(max(x, workarea.x), max(workarea.x, workarea.x + workarea.width - width))
        new_y = min(max(y, workarea.y), max(workarea.y, workarea.y + workarea.height - height))
        if (new_x, new_y) != (x, y):
            self.move(new_x, new_y)
        return GLib.SOURCE_REMOVE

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
