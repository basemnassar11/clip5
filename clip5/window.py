"""The floating Clip5 HUD window.

The HUD is an undecorated GTK3 X11 window kept above normal windows, visible
on every workspace, and hidden from the taskbar and the window switcher. Its
chrome is deliberately opaque: rounded transparent corners need a correctly
configured RGBA visual, and a square opaque frame cannot leak black corner
artifacts under XWayland.

Position is remembered across restarts and clamped into a monitor work area
after placement, resizes, and monitor changes so the HUD cannot become
unreachable. Only the header starts a window move; card clicks copy.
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
from .theme import ThemeController


def _clamp_into_workarea(
    x: int,
    y: int,
    width: int,
    height: int,
    workarea: Gdk.Rectangle,
) -> tuple[int, int]:
    max_x = max(workarea.x, workarea.x + workarea.width - width)
    max_y = max(workarea.y, workarea.y + workarea.height - height)
    return (
        min(max(x, workarea.x), max_x),
        min(max(y, workarea.y), max_y),
    )


class HudWindow(Gtk.Window):
    """Compact, frameless, always-on-top clipboard HUD shell."""

    def __init__(
        self,
        application: Gtk.Application | None = None,
        on_copy_back: Callable[[str], None] | None = None,
        on_toggle_pause: Callable[[], None] | None = None,
        *,
        on_pin: Callable[[str], object] | None = None,
        on_unpin: Callable[[str], bool] | None = None,
        on_delete: Callable[[str], bool] | None = None,
        on_clear_all: Callable[[], None] | None = None,
        on_hide: Callable[[], None] | None = None,
        on_collapse: Callable[[], None] | None = None,
        on_expand: Callable[[], None] | None = None,
        initial_position: tuple[int, int] | None = None,
        on_position_changed: Callable[[int, int], None] | None = None,
    ) -> None:
        super().__init__(
            title=constants.APP_NAME,
            type=Gtk.WindowType.TOPLEVEL,
            application=application,
        )
        self._placed = False
        self._initial_position = initial_position
        self._current_position = initial_position
        self._last_saved_position = initial_position
        self._on_position_changed = on_position_changed
        self._on_hide = on_hide
        self._collapsed = False
        self._clamp_source: int | None = None
        self._position_save_source: int | None = None
        self._display: Gdk.Display | None = None
        self._display_handlers: list[int] = []
        self._monitor_handlers: list[tuple[Gdk.Monitor, int]] = []

        self._on_copy_back = on_copy_back if on_copy_back is not None else self._ignore_copy_back
        self._view = HudView(
            self._on_copy_back,
            on_drag_start=self._begin_move_drag,
            on_toggle_pause=on_toggle_pause,
            on_pin=on_pin,
            on_unpin=on_unpin,
            on_delete=on_delete,
            on_clear_all=on_clear_all,
            on_collapse=on_collapse,
            on_expand=on_expand,
        )
        self._surface = Gtk.EventBox()
        self._surface.add(self._view)
        self._theme = ThemeController(self)
        self._configure_window()
        self._rgba = self._enable_rgba()
        self._surface.set_visible_window(self._rgba)
        if self._rgba:
            self.get_style_context().add_class("clip5-transparent")
            self._surface.get_style_context().add_class("clip5-surface")
        self.add(self._surface)
        self._theme.start()
        self._watch_display()
        self.connect("map-event", self._on_map_event)
        self.connect("size-allocate", self._on_size_allocate)
        self.connect("configure-event", self._on_configure_event)
        self.connect("delete-event", self._on_delete_event)
        self.connect("destroy", self._on_destroy)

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

    def _enable_rgba(self) -> bool:
        self.set_app_paintable(True)
        screen = Gdk.Screen.get_default()
        if screen is None or not screen.is_composited():
            return False
        visual = screen.get_rgba_visual()
        if visual is None:
            return False
        self.set_visual(visual)
        return True

    def render(self, state: HUDState) -> None:
        """Render a snapshot and follow the controller's visibility."""
        self._view.render(state)
        if state.collapsed != self._collapsed:
            self._collapsed = state.collapsed
            self._resize_for_mode(state.collapsed)
        self._sync_visibility(state.visible)
        self._schedule_clamp()

    def _sync_visibility(self, visible: bool) -> None:
        if visible == self.get_visible():
            return
        if visible:
            self.show_hud()
        else:
            self.hide()

    def show_hud(self) -> None:
        """Show the HUD and place it at the saved or default position."""
        self.show_all()
        self._view.apply_collapsed(self._collapsed)
        self._resize_for_mode(self._collapsed)
        self.present()
        self._place_if_needed()

    def _resize_for_mode(self, collapsed: bool) -> None:
        if collapsed:
            self.set_default_size(constants.PILL_WIDTH, constants.PILL_HEIGHT)
            self.resize(constants.PILL_WIDTH, constants.PILL_HEIGHT)
            return
        self.set_default_size(constants.HUD_WIDTH, -1)
        _minimum, natural = self._view.get_preferred_height()
        self.resize(constants.HUD_WIDTH, max(1, natural))

    def flush_position(self) -> None:
        """Persist the current position immediately, cancelling the debounce."""
        if self._position_save_source is not None:
            GLib.source_remove(self._position_save_source)
            self._position_save_source = None
        self._save_position()

    def _watch_display(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        self._display = display
        self._display_handlers = [
            display.connect("monitor-added", self._on_monitor_added),
            display.connect("monitor-removed", self._on_monitor_removed),
        ]
        for index in range(display.get_n_monitors()):
            monitor = display.get_monitor(index)
            if monitor is not None:
                self._watch_monitor(monitor)

    def _watch_monitor(self, monitor: Gdk.Monitor) -> None:
        handler = monitor.connect("invalidate", self._on_monitor_invalidated)
        self._monitor_handlers.append((monitor, handler))

    def _unwatch_monitor(self, monitor: Gdk.Monitor) -> None:
        remaining: list[tuple[Gdk.Monitor, int]] = []
        for watched, handler in self._monitor_handlers:
            if watched is monitor:
                watched.disconnect(handler)
            else:
                remaining.append((watched, handler))
        self._monitor_handlers = remaining

    def _on_monitor_added(self, _display: Gdk.Display, monitor: Gdk.Monitor) -> None:
        self._watch_monitor(monitor)
        self._schedule_clamp()

    def _on_monitor_removed(self, _display: Gdk.Display, monitor: Gdk.Monitor) -> None:
        self._unwatch_monitor(monitor)
        self._schedule_clamp()

    def _on_monitor_invalidated(self, _monitor: Gdk.Monitor) -> None:
        self._schedule_clamp()

    def _on_map_event(self, _window: Gdk.Window, _event: Gdk.Event) -> bool:
        GLib.idle_add(self._place_if_needed)
        return False

    def _on_size_allocate(self, _widget: Gtk.Widget, _allocation: Gdk.Rectangle) -> None:
        if self._placed:
            self._schedule_clamp()
        else:
            GLib.idle_add(self._place_if_needed)

    def _on_configure_event(self, _widget: Gtk.Widget, event: Gdk.EventConfigure) -> bool:
        if not self._placed:
            return False
        self._current_position = (event.x, event.y)
        self._schedule_position_save()
        return False

    def _on_delete_event(self, _widget: Gtk.Widget, _event: Gdk.Event) -> bool:
        """Turn a window-manager close (Alt+F4) into a hide request, never a destroy."""
        if self._on_hide is not None:
            self._on_hide()
        return True

    def _on_destroy(self, _widget: Gtk.Widget) -> None:
        for source in (self._clamp_source, self._position_save_source):
            if source is not None:
                GLib.source_remove(source)
        self._clamp_source = None
        self._position_save_source = None
        self._theme.stop()
        for monitor, handler in self._monitor_handlers:
            monitor.disconnect(handler)
        self._monitor_handlers.clear()
        if self._display is not None:
            for handler in self._display_handlers:
                self._display.disconnect(handler)
            self._display_handlers = []
        self._display = None

    def _schedule_clamp(self) -> None:
        if self._clamp_source is not None:
            return
        self._clamp_source = GLib.idle_add(self._clamp_on_screen)

    def _clamp_on_screen(self) -> bool:
        self._clamp_source = None
        if not self._placed:
            return GLib.SOURCE_REMOVE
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

        x, y = self._known_position()
        new_x, new_y = _clamp_into_workarea(x, y, width, height, monitor.get_workarea())
        if (new_x, new_y) != (x, y):
            self._move_to(new_x, new_y)
        return GLib.SOURCE_REMOVE

    def _known_position(self) -> tuple[int, int]:
        if self._current_position is not None:
            return self._current_position
        return self.get_position()

    def _move_to(self, x: int, y: int) -> None:
        self._current_position = (x, y)
        self.move(x, y)

    def _schedule_position_save(self) -> None:
        if self._on_position_changed is None:
            return
        if self._position_save_source is not None:
            GLib.source_remove(self._position_save_source)
        self._position_save_source = GLib.timeout_add(
            constants.POSITION_SAVE_DEBOUNCE_MS,
            self._save_position,
        )

    def _save_position(self) -> bool:
        self._position_save_source = None
        if not self._placed or self._on_position_changed is None:
            return GLib.SOURCE_REMOVE
        position = self._known_position()
        if position == self._last_saved_position:
            return GLib.SOURCE_REMOVE
        self._last_saved_position = position
        self._on_position_changed(*position)
        return GLib.SOURCE_REMOVE

    def _place_if_needed(self) -> bool:
        if self._placed:
            return GLib.SOURCE_REMOVE

        display = Gdk.Display.get_default()
        if display is None:
            return GLib.SOURCE_REMOVE

        width, height = self.get_size()
        if width <= 1 or height <= 1:
            return GLib.SOURCE_REMOVE

        monitor: Gdk.Monitor | None
        if self._initial_position is not None:
            x, y = self._initial_position
            monitor = self._monitor_containing(display, x, y)
        else:
            x = y = 0
            monitor = display.get_primary_monitor() or display.get_monitor(0)

        if monitor is None:
            if self._initial_position is not None:
                self._move_to(*self._initial_position)
                self._placed = True
            return GLib.SOURCE_REMOVE

        workarea = monitor.get_workarea()
        if self._initial_position is None:
            x = workarea.x + workarea.width - width - constants.HUD_MARGIN
            y = workarea.y + workarea.height - height - constants.HUD_MARGIN
        x, y = _clamp_into_workarea(x, y, width, height, workarea)
        self._move_to(x, y)
        self._placed = True
        self._schedule_clamp()
        self._schedule_position_save()
        return GLib.SOURCE_REMOVE

    @staticmethod
    def _monitor_containing(display: Gdk.Display, x: int, y: int) -> Gdk.Monitor | None:
        for index in range(display.get_n_monitors()):
            monitor = display.get_monitor(index)
            if monitor is None:
                continue
            geometry = monitor.get_geometry()
            if (
                geometry.x <= x < geometry.x + geometry.width
                and geometry.y <= y < geometry.y + geometry.height
            ):
                return monitor
        return display.get_primary_monitor() or display.get_monitor(0)

    def _begin_move_drag(self, x_root: float, y_root: float, time: int) -> bool:
        window = self.get_window()
        if window is None:
            return False
        window.begin_move_drag(1, int(x_root), int(y_root), int(time))
        return True
