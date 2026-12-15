"""The HUD's Pill view: the collapsed, draggable handle.

A Pill click expands the HUD; pointer movement beyond a small threshold moves
the window instead, so a click can never drag it and a drag can never expand it.
"""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, Gtk

from . import constants
from .models import HUDState

PILL_TOOLTIP = "Click to expand; drag to move"
PILL_GLYPH = "📋"

DragStart = Callable[[float, float, int], bool]


def entry_count_label(count: int) -> str:
    return "1 entry" if count == 1 else f"{count} entries"


class PillView(Gtk.EventBox):
    """The collapsed HUD: a compact handle with the Entry count and Pause dot."""

    def __init__(
        self,
        *,
        on_expand: Callable[[], None],
        on_drag_start: DragStart | None = None,
    ) -> None:
        super().__init__()
        self._on_expand = on_expand
        self._on_drag_start = on_drag_start
        self._press_root: tuple[float, float] | None = None
        self._press_time = 0
        self._dragging = False
        self._count = 0
        self._paused = False

        self.get_style_context().add_class("clip5-pill")
        self.set_size_request(constants.PILL_WIDTH, constants.PILL_HEIGHT)
        self.set_tooltip_text(PILL_TOOLTIP)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.BUTTON1_MOTION_MASK
        )

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        row.set_halign(Gtk.Align.CENTER)
        row.set_valign(Gtk.Align.CENTER)
        glyph = Gtk.Label(label=PILL_GLYPH)
        glyph.get_style_context().add_class("clip5-pill-glyph")
        self._count_label = Gtk.Label(label="0")
        self._count_label.get_style_context().add_class("clip5-pill-count")
        self._pause_dot = Gtk.Label(label="●")
        self._pause_dot.set_no_show_all(True)
        self._pause_dot.get_style_context().add_class("clip5-pill-paused")
        self._pause_dot.get_accessible().set_name("Recording paused")
        row.pack_start(glyph, False, False, 0)
        row.pack_start(self._count_label, False, False, 0)
        row.pack_start(self._pause_dot, False, False, 0)
        self.add(row)

        self.connect("button-press-event", self._on_button_press)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("button-release-event", self._on_button_release)
        self._update_accessible_name()

    def render(self, state: HUDState) -> None:
        """Show the current Entry count and Pause state inside the Pill."""
        count = str(state.count)
        if count != self._count_label.get_text():
            self._count_label.set_text(count)
        self._count = state.count
        if state.paused != self._paused:
            self._paused = state.paused
            self._pause_dot.set_visible(state.paused)
        self._update_accessible_name()

    def _update_accessible_name(self) -> None:
        parts = [f"{constants.APP_NAME}, {entry_count_label(self._count)}"]
        if self._paused:
            parts.append("recording paused")
        parts.append("click to expand, drag to move")
        self.get_accessible().set_name(", ".join(parts))

    def _on_button_press(self, _widget: Gtk.Widget, event: object) -> bool:
        if getattr(event, "button", 0) != 1:
            return False
        self._press_root = (float(getattr(event, "x_root", 0)), float(getattr(event, "y_root", 0)))
        self._press_time = int(getattr(event, "time", 0))
        self._dragging = False
        return True

    def _on_motion(self, _widget: Gtk.Widget, event: object) -> bool:
        if self._press_root is None:
            return False
        state = getattr(event, "state", 0)
        if not int(state) & int(Gdk.ModifierType.BUTTON1_MASK):
            self._press_root = None
            self._dragging = False
            return False
        if self._dragging or self._on_drag_start is None:
            return False
        x_root = float(getattr(event, "x_root", 0))
        y_root = float(getattr(event, "y_root", 0))
        dx = x_root - self._press_root[0]
        dy = y_root - self._press_root[1]
        threshold = constants.PILL_DRAG_THRESHOLD
        if dx * dx + dy * dy < threshold * threshold:
            return False
        self._dragging = True
        return self._on_drag_start(x_root, y_root, self._press_time)

    def _on_button_release(self, _widget: Gtk.Widget, event: object) -> bool:
        if getattr(event, "button", 0) != 1:
            return False
        pressed = self._press_root is not None
        dragging = self._dragging
        self._press_root = None
        self._dragging = False
        if pressed and not dragging:
            self._on_expand()
        return True
