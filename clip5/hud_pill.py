"""The HUD's Pill view: the collapsed, draggable handle.

A Pill click expands the HUD; pointer movement beyond a small threshold moves
the window instead, so a click can never drag it and a drag can never expand it.
"""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, Gtk

from . import constants
from .controller import ClipController
from .hud_card import defer
from .hud_presentation import HudPresentation, exceeds_drag_threshold, present
from .models import HUDState

PILL_TOOLTIP = "Click to expand; drag to move"
PILL_ICON = "edit-paste-symbolic"

DragStart = Callable[[float, float, int], bool]


class PillView(Gtk.EventBox):
    """The collapsed HUD: a compact handle with the Entry count and Pause dot."""

    def __init__(
        self,
        controller: ClipController,
        *,
        on_drag_start: DragStart | None = None,
    ) -> None:
        super().__init__()
        self._controller = controller
        self._on_drag_start = on_drag_start
        self._press_root: tuple[float, float] | None = None
        self._press_time = 0
        self._dragging = False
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
        glyph = Gtk.Image.new_from_icon_name(PILL_ICON, Gtk.IconSize.MENU)
        glyph.get_style_context().add_class("clip5-pill-glyph")
        self._count_label = Gtk.Label(label="0")
        self._count_label.set_size_request(22, 20)
        self._count_label.get_style_context().add_class("clip5-plate")
        self._pause_dot = Gtk.Image.new_from_icon_name(
            "media-playback-pause-symbolic", Gtk.IconSize.MENU
        )
        self._pause_dot.set_no_show_all(True)
        self._pause_dot.get_style_context().add_class("clip5-pill-paused")
        self._pause_dot.get_accessible().set_name("Recording paused")
        row.pack_start(glyph, False, False, 0)
        row.pack_start(self._count_label, False, False, 0)
        row.pack_start(self._pause_dot, False, False, 0)
        # The Pill is no_show_all inside the HUD, so the window's show_all()
        # never reaches these children: show them here.
        row.show_all()
        self.add(row)

        self.connect("button-press-event", self._on_button_press)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("button-release-event", self._on_button_release)
        self.render(present(HUDState()))

    def render(self, shown: HudPresentation) -> None:
        """Show the current Entry count and Pause state inside the Pill."""
        if shown.pill_count != self._count_label.get_text():
            self._count_label.set_text(shown.pill_count)
        if shown.paused != self._paused:
            self._paused = shown.paused
            self._pause_dot.set_visible(shown.paused)
        self.get_accessible().set_name(shown.pill_name)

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
        if not exceeds_drag_threshold(dx, dy):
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
            defer(self._controller.expand)
        return True
