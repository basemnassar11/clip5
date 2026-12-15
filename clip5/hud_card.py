"""The HUD's hook rows: a numbered Entry card, and the hollow hook that fills it.

Every row is one hook of the rack: a numeral plate, the Entry text, and a
fixed-width action rail. Copy-back swaps the rail for "Copied!" in place, so
the row never changes size under the pointer.
"""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, GLib, Gtk, Pango

from . import constants
from .controller import ClipController
from .hud_presentation import ROW_LINE_CHARS, CardView, entry_preview



def defer(action: Callable[[], object]) -> None:
    """Run an action once the current GTK event has been dispatched.

    Card controls rebuild the card list, and a card must not be destroyed while
    one of its own children is still emitting ``clicked``.
    """

    def run() -> bool:
        action()
        return GLib.SOURCE_REMOVE

    GLib.idle_add(run)


RAIL_WIDTH = 56
CARD_KEYS = "Enter copies, P pins or unpins, Delete removes"
ROW_HEIGHT = 44  # ponytail: a minimum; under Large Text two-line Entries grow past it. Size from Pango metrics if mixed heights matter.
# One left edge for the whole HUD: title, section labels, plates and notice.
INSET = 12


def build_plate(number: int) -> Gtk.Label:
    """The numeral plate that leads every hook row."""
    plate = Gtk.Label(label=str(number))
    plate.set_size_request(24, 24)
    plate.set_valign(Gtk.Align.CENTER)
    plate.set_margin_start(INSET)
    plate.set_margin_end(8)  # the numeral sits close to the Entry it labels
    plate.get_style_context().add_class("clip5-plate")
    return plate


def icon_button(icon: str, tooltip: str, action: Callable[[], None], *classes: str) -> Gtk.Button:
    """A flat symbolic-icon button whose accessible name matches its tooltip."""
    button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.MENU)
    button.set_relief(Gtk.ReliefStyle.NONE)
    button.set_focus_on_click(False)
    button.set_valign(Gtk.Align.CENTER)
    button.set_tooltip_text(tooltip)
    button.get_accessible().set_name(tooltip)
    context = button.get_style_context()
    context.add_class("clip5-action")
    for name in classes:
        context.add_class(name)
    button.connect("clicked", lambda _button: action())
    return button


class EmptyHook(Gtk.Box):
    """A hook with no Entry on it: a hollow plate and a quiet label."""

    def __init__(self, number: int, label: str) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.set_size_request(-1, ROW_HEIGHT)
        context = self.get_style_context()
        context.add_class("clip5-row")
        context.add_class("clip5-hook-empty")
        text = Gtk.Label(label=label, xalign=0.0)
        text.get_style_context().add_class("clip5-hook-label")
        self.pack_start(build_plate(number), False, False, 0)
        self.pack_start(text, True, True, 0)
        self.key = (number, label)


class EntryCard(Gtk.EventBox):
    """One numbered, clickable Entry row with an inline Copy-back confirmation."""

    def __init__(
        self,
        number: int,
        view: CardView,
        controller: ClipController,
    ) -> None:
        super().__init__()
        self._view = view
        pinned = view.pinned
        self._controller = controller
        self.key = (number, view)

        context = self.get_style_context()
        context.add_class("clip5-row")
        context.add_class("clip5-card")
        if pinned:
            context.add_class("clip5-pin")
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.set_tooltip_text(view.text[: constants.TOOLTIP_MAX_CHARS])
        preview = entry_preview(view.text)
        accessible = self.get_accessible()
        accessible.set_name(f"Copy {preview[:80]} to the clipboard")
        accessible.set_description(CARD_KEYS)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        row.set_size_request(-1, ROW_HEIGHT)
        text = Gtk.Label(label=preview, xalign=0.0, yalign=0.5)
        text.set_line_wrap(True)
        text.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        text.set_lines(2)
        text.set_ellipsize(Pango.EllipsizeMode.END)
        text.set_max_width_chars(ROW_LINE_CHARS)
        text.set_hexpand(True)
        text.set_margin_top(6)
        text.set_margin_bottom(6)
        text.get_style_context().add_class("clip5-card-text")

        pin_button = icon_button(
            "view-pin-symbolic",
            view.pin_tooltip,
            self._toggle_pin,
            "clip5-pin-toggle",
        )
        pin_button.set_sensitive(view.pin_enabled)
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        actions.set_halign(Gtk.Align.END)
        actions.pack_start(pin_button, False, False, 0)
        actions.pack_start(
            icon_button("window-close-symbolic", "Delete this entry", self._delete, "clip5-delete"),
            False,
            False,
            0,
        )
        confirmation = Gtk.Label(label="Copied!", xalign=1.0)
        confirmation.get_style_context().add_class("clip5-copied")

        self._rail = Gtk.Stack()
        self._rail.set_size_request(RAIL_WIDTH, -1)
        self._rail.set_margin_end(8)
        self._rail.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._rail.set_transition_duration(150)
        self._rail.add_named(actions, "actions")
        self._rail.add_named(confirmation, "copied")

        row.pack_start(build_plate(number), False, False, 0)
        row.pack_start(text, True, True, 0)
        row.pack_start(self._rail, False, False, 0)
        self.add(row)

        self.connect("button-release-event", self._on_button_release)
        self.connect("key-press-event", self._on_key_press)
        self.set_can_focus(True)

    @property
    def view(self) -> CardView:
        return self._view

    def set_confirmed(self, confirmed: bool) -> None:
        self._rail.set_visible_child_name("copied" if confirmed else "actions")
        context = self.get_style_context()
        if confirmed:
            context.add_class("clip5-taken")
        else:
            context.remove_class("clip5-taken")

    def _toggle_pin(self) -> None:
        text = self._view.text
        if self._view.pinned:
            defer(lambda: self._controller.unpin(text))
        else:
            defer(lambda: self._controller.pin(text))

    def _delete(self) -> None:
        text = self._view.text
        defer(lambda: self._controller.delete(text))

    def _on_button_release(self, _widget: Gtk.Widget, event: object) -> bool:
        button = getattr(event, "button", 0)
        if button != 1:
            return False
        self._controller.copy_back(self._view.text)
        return True

    def _on_key_press(self, _widget: Gtk.Widget, event: object) -> bool:
        # Tab stops on the card, never inside it (a focusable GTK 3 container
        # keeps focus off its children), so the rail's actions have keys here.
        keyval = getattr(event, "keyval", 0)
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self._controller.copy_back(self._view.text)
        elif keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
            self._delete()
        elif keyval in (Gdk.KEY_p, Gdk.KEY_P):
            self._toggle_pin()
        else:
            return False
        return True
