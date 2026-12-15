"""The HUD's Entry card: one clickable Entry with an inline Copy-back confirmation."""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, GLib, Gtk, Pango

from . import constants
from .models import Entry

CARD_TEXT_MAX_CHARS = 36

Action = Callable[[str], bool]


def _ignore_action(_text: str) -> bool:
    return True


def defer(action: Callable[[], None]) -> None:
    """Run an action once the current GTK event has been dispatched.

    Card controls rebuild the card list, and a card must not be destroyed while
    one of its own children is still emitting ``clicked``.
    """

    def run() -> bool:
        action()
        return GLib.SOURCE_REMOVE

    GLib.idle_add(run)


class EntryCard(Gtk.EventBox):
    """One clickable Entry card with an inline Copy-back confirmation."""

    def __init__(
        self,
        entry: Entry,
        *,
        pinned: bool,
        on_copy_back: Callable[[str], None],
        on_pin: Action | None = None,
        on_unpin: Action | None = None,
        on_delete: Action | None = None,
        pin_limit_reached: bool = False,
    ) -> None:
        super().__init__()
        self._text = entry.text
        self._pinned = pinned
        self._on_copy_back = on_copy_back
        self._on_pin = on_pin if on_pin is not None else _ignore_action
        self._on_unpin = on_unpin if on_unpin is not None else _ignore_action
        self._on_delete = on_delete if on_delete is not None else _ignore_action

        context = self.get_style_context()
        context.add_class("clip5-card")
        if pinned:
            context.add_class("clip5-pin")
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.set_tooltip_text(entry.text[: constants.TOOLTIP_MAX_CHARS])
        self.get_accessible().set_name(f"Copy {entry.text[:80]} to the clipboard")

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        text = Gtk.Label(label=entry.text, xalign=0.0, yalign=0.0)
        text.set_line_wrap(True)
        text.set_lines(2)
        text.set_ellipsize(Pango.EllipsizeMode.END)
        text.set_max_width_chars(CARD_TEXT_MAX_CHARS)
        text.set_hexpand(True)
        text.get_style_context().add_class("clip5-card-text")

        self._confirmation = Gtk.Label(label="Copied!", xalign=1.0, yalign=0.5)
        self._confirmation.set_no_show_all(True)
        self._confirmation.get_style_context().add_class("clip5-copied")

        row.pack_start(text, True, True, 0)
        if pinned:
            row.pack_start(self._build_pin_badge(), False, False, 0)
        row.pack_end(
            self._action_button("×", "Delete this entry", self._delete, "clip5-delete"),
            False,
            False,
            0,
        )
        pin_button = self._action_button(
            "Unpin" if pinned else "Pin",
            "Unpin this entry" if pinned else "Pin this entry",
            self._toggle_pin,
        )
        if not pinned and pin_limit_reached:
            pin_button.set_sensitive(False)
            pin_button.set_tooltip_text("Pin limit reached")
            pin_button.get_accessible().set_name("Pin limit reached")
        row.pack_end(pin_button, False, False, 0)
        row.pack_end(self._confirmation, False, False, 0)
        self.add(row)

        self.connect("button-release-event", self._on_button_release)
        self.connect("key-press-event", self._on_key_press)
        self.set_can_focus(True)

    @property
    def text(self) -> str:
        return self._text

    @property
    def pinned(self) -> bool:
        return self._pinned

    def set_confirmed(self, confirmed: bool) -> None:
        if confirmed:
            self._confirmation.show()
        else:
            self._confirmation.hide()

    @staticmethod
    def _build_pin_badge() -> Gtk.Label:
        badge = Gtk.Label(label="PIN", yalign=0.5)
        badge.get_style_context().add_class("clip5-pin-badge")
        return badge

    def _action_button(
        self,
        label: str,
        tooltip: str,
        action: Callable[[], None],
        *extra_classes: str,
    ) -> Gtk.Button:
        button = Gtk.Button(label=label)
        button.set_relief(Gtk.ReliefStyle.NONE)
        button.set_focus_on_click(False)
        button.set_tooltip_text(tooltip)
        button.get_accessible().set_name(tooltip)
        context = button.get_style_context()
        context.add_class("clip5-action")
        for name in extra_classes:
            context.add_class(name)
        button.connect("clicked", lambda _button: action())
        return button

    def _toggle_pin(self) -> None:
        action = self._on_unpin if self._pinned else self._on_pin
        action(self._text)

    def _delete(self) -> None:
        self._on_delete(self._text)

    def _on_button_release(self, _widget: Gtk.Widget, event: object) -> bool:
        button = getattr(event, "button", 0)
        if button != 1:
            return False
        self._on_copy_back(self._text)
        return True

    def _on_key_press(self, _widget: Gtk.Widget, event: object) -> bool:
        keyval = getattr(event, "keyval", 0)
        if keyval in (0xFF0D, 0xFF8D, 0x20):
            self._on_copy_back(self._text)
            return True
        return False
