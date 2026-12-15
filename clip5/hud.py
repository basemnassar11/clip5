"""GTK3 widgets that render a Clip5 HUDState.

Pins render above Recents. Cards are monospace, show at most two ellipsized
lines, expose the full text as a tooltip, and copy their Entry back on a left
click. The Pin/Unpin and delete controls are separate buttons, so they never
trigger the card's Copy-back, and Clear All sits in the HUD footer beside the
temporary Pin Limit notice.

The header's collapse control swaps the expanded HUD for the Pill, a compact
draggable handle that shows the Entry count and the Pause state. A Pill click
expands the HUD; pointer movement beyond a small threshold moves the window
instead, so a click can never drag it and a drag can never expand it.
"""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, GLib, Gtk, Pango

from . import constants
from .models import Entry, HUDState

CARD_TEXT_MAX_CHARS = 36
PAUSE_TOOLTIP = "Stop capturing new clipboard text"
RESUME_TOOLTIP = "Resume capturing clipboard text"
PIN_LIMIT_NOTICE = "Pin limit reached"
NOTICE_MILLISECONDS = max(1, round(constants.CONFIRMATION_SECONDS * 1000))
COLLAPSE_TOOLTIP = "Collapse to the pill"
PILL_TOOLTIP = "Click to expand; drag to move"
PILL_GLYPH = "📋"

Action = Callable[[str], bool]
DragStart = Callable[[float, float, int], bool]


def entry_count_label(count: int) -> str:
    return "1 entry" if count == 1 else f"{count} entries"


def _ignore_toggle_pause() -> None:
    return None


def _ignore_action(_text: str) -> bool:
    return True


def _ignore_clear_all() -> None:
    return None


def _ignore_collapsed(_collapsed: bool) -> None:
    return None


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


class HudView(Gtk.Box):
    """The HUD body rendered from a HUDState snapshot."""

    def __init__(
        self,
        on_copy_back: Callable[[str], None],
        *,
        on_drag_start: DragStart | None = None,
        on_toggle_pause: Callable[[], None] | None = None,
        on_pin: Action | None = None,
        on_unpin: Action | None = None,
        on_delete: Action | None = None,
        on_clear_all: Callable[[], None] | None = None,
        on_collapsed_changed: Callable[[bool], None] | None = None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._on_copy_back = on_copy_back
        self._on_toggle_pause = (
            on_toggle_pause if on_toggle_pause is not None else _ignore_toggle_pause
        )
        self._paused = False
        self._collapsed = False
        self._on_pin = on_pin if on_pin is not None else _ignore_action
        self._on_unpin = on_unpin if on_unpin is not None else _ignore_action
        self._on_delete = on_delete if on_delete is not None else _ignore_action
        self._on_clear_all = (
            on_clear_all if on_clear_all is not None else _ignore_clear_all
        )
        self._on_collapsed_changed = (
            on_collapsed_changed if on_collapsed_changed is not None else _ignore_collapsed
        )
        self._notice_source: int | None = None
        self._pause_indicator = self._build_pause_indicator()
        self._pause_button = self._build_pause_button()
        self._collapse_button = self._build_collapse_button()

        self._count = Gtk.Label(label=entry_count_label(0), xalign=1.0)
        self._count.set_hexpand(True)
        self._count.get_style_context().add_class("clip5-count")

        self._pins_label, self._pins_box = self._build_section("Pins")
        self._recents_label, self._recents_box = self._build_section("Recents")
        self._empty = self._build_empty_state()
        self._notice = self._build_notice()
        self._clear_button = self._build_clear_button()

        self._body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._body.set_border_width(14)
        self._body.pack_start(self._build_header(self._count, on_drag_start), False, False, 0)
        self._body.pack_start(
            Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),
            False,
            False,
            0,
        )
        self._body.pack_start(self._pins_label, False, False, 0)
        self._body.pack_start(self._pins_box, False, False, 0)
        self._body.pack_start(self._recents_label, False, False, 0)
        self._body.pack_start(self._recents_box, False, False, 0)
        self._body.pack_start(self._empty, False, False, 0)
        self._body.pack_start(
            Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),
            False,
            False,
            0,
        )
        self._body.pack_start(self._build_footer(), False, False, 0)

        self._pill = PillView(on_expand=self.expand, on_drag_start=on_drag_start)
        self._pill.set_no_show_all(True)
        self.pack_start(self._body, True, True, 0)
        self.pack_start(self._pill, False, False, 0)
        self._empty.show()

    @property
    def is_collapsed(self) -> bool:
        return self._collapsed

    def collapse(self) -> None:
        self.set_collapsed(True)

    def expand(self) -> None:
        self.set_collapsed(False)

    def set_collapsed(self, collapsed: bool) -> None:
        """Swap the expanded HUD for the Pill, or restore it."""
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        self.apply_collapsed()
        self._on_collapsed_changed(collapsed)

    def apply_collapsed(self) -> None:
        """Show the Pill or the expanded HUD without notifying the window."""
        self._body.set_visible(not self._collapsed)
        self._pill.set_visible(self._collapsed)

    def _build_pause_indicator(self) -> Gtk.Label:
        indicator = Gtk.Label(label="PAUSED")
        indicator.set_no_show_all(True)
        indicator.set_valign(Gtk.Align.CENTER)
        indicator.get_style_context().add_class("clip5-paused-indicator")
        indicator.get_accessible().set_name("Recording paused")
        return indicator

    def _build_pause_button(self) -> Gtk.Button:
        button = Gtk.Button(label="Pause")
        button.set_relief(Gtk.ReliefStyle.NONE)
        button.set_valign(Gtk.Align.CENTER)
        button.set_tooltip_text(PAUSE_TOOLTIP)
        button.get_style_context().add_class("clip5-pause-button")
        button.get_accessible().set_name("Pause clipboard recording")
        button.connect("clicked", self._on_pause_clicked)
        return button

    def _on_pause_clicked(self, _button: Gtk.Button) -> None:
        self._on_toggle_pause()

    def _build_collapse_button(self) -> Gtk.Button:
        button = Gtk.Button(label="▾")
        button.set_relief(Gtk.ReliefStyle.NONE)
        button.set_valign(Gtk.Align.CENTER)
        button.set_tooltip_text(COLLAPSE_TOOLTIP)
        button.get_accessible().set_name("Collapse the HUD to the pill")
        context = button.get_style_context()
        context.add_class("clip5-action")
        context.add_class("clip5-collapse")
        button.connect("clicked", lambda _button: defer(self.collapse))
        return button

    def _build_header(
        self,
        count: Gtk.Label,
        on_drag_start: DragStart | None,
    ) -> Gtk.EventBox:
        header = Gtk.EventBox()
        header.set_visible_window(False)
        header.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        header.get_style_context().add_class("clip5-header")
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label=constants.APP_NAME, xalign=0.0)
        title.get_style_context().add_class("clip5-title")
        row.pack_start(title, False, False, 0)
        row.pack_start(count, False, False, 0)
        row.pack_start(self._pause_indicator, False, False, 0)
        row.pack_end(self._pause_button, False, False, 0)
        row.pack_end(self._collapse_button, False, False, 0)
        header.add(row)
        if on_drag_start is not None:
            header.connect("button-press-event", self._on_header_button_press, on_drag_start)
        return header

    def _build_section(self, title: str) -> tuple[Gtk.Label, Gtk.Box]:
        label = Gtk.Label(label=title, xalign=0.0)
        label.set_no_show_all(True)
        label.get_style_context().add_class("clip5-section")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_no_show_all(True)
        return label, box

    @staticmethod
    def _on_header_button_press(
        _widget: Gtk.Widget,
        event: object,
        on_drag_start: DragStart,
    ) -> bool:
        if getattr(event, "button", 0) != 1:
            return False
        return on_drag_start(
            float(getattr(event, "x_root", 0)),
            float(getattr(event, "y_root", 0)),
            int(getattr(event, "time", 0)),
        )

    def _build_empty_state(self) -> Gtk.Label:
        empty = Gtk.Label(
            label="No entries yet.\nCopy text and it will appear here.",
            xalign=0.0,
            yalign=0.0,
        )
        empty.set_line_wrap(True)
        empty.set_no_show_all(True)
        empty.get_style_context().add_class("clip5-empty")
        return empty

    def _build_notice(self) -> Gtk.Label:
        notice = Gtk.Label(label="", xalign=0.0)
        notice.set_no_show_all(True)
        notice.get_style_context().add_class("clip5-notice")
        return notice

    def _build_clear_button(self) -> Gtk.Button:
        button = Gtk.Button(label="Clear All")
        button.set_relief(Gtk.ReliefStyle.NONE)
        button.set_tooltip_text("Remove every entry")
        button.get_accessible().set_name("Clear all entries")
        context = button.get_style_context()
        context.add_class("clip5-action")
        context.add_class("clip5-clear")
        button.connect("clicked", lambda _button: defer(self._on_clear_all))
        return button

    def _build_footer(self) -> Gtk.Box:
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        footer.pack_start(self._notice, True, True, 0)
        footer.pack_end(self._clear_button, False, False, 0)
        return footer

    def render(self, state: HUDState) -> None:
        self._count.set_text(entry_count_label(state.count))
        self._render_pause(state.paused)
        pin_limit_reached = len(state.pins) >= constants.PINS_CAPACITY
        self._sync_cards(self._pins_box, state.pins, pinned=True, copied_text=state.copied_text)
        self._sync_cards(
            self._recents_box,
            state.recents,
            pinned=False,
            copied_text=state.copied_text,
            pin_limit_reached=pin_limit_reached,
        )
        self._set_section_visible(self._pins_label, self._pins_box, visible=bool(state.pins))
        self._set_section_visible(
            self._recents_label,
            self._recents_box,
            visible=bool(state.recents),
        )
        self._empty.set_visible(state.count == 0)
        self._clear_button.set_sensitive(state.count > 0)
        self._pill.render(state)
        if state.copy_error:
            self._show_notice("Copy failed")


    def _render_pause(self, paused: bool) -> None:
        if paused == self._paused:
            return
        self._paused = paused
        self._pause_button.set_label("Resume" if paused else "Pause")
        self._pause_button.set_tooltip_text(RESUME_TOOLTIP if paused else PAUSE_TOOLTIP)
        self._pause_button.get_accessible().set_name(
            "Resume clipboard recording" if paused else "Pause clipboard recording"
        )
        self._pause_indicator.set_visible(paused)
        context = self.get_style_context()
        if paused:
            context.add_class("clip5-paused")
        else:
            context.remove_class("clip5-paused")



    @staticmethod
    def _set_section_visible(label: Gtk.Label, box: Gtk.Box, *, visible: bool) -> None:
        label.set_visible(visible)
        box.set_visible(visible)

    def _sync_cards(
        self,
        container: Gtk.Box,
        entries: tuple[Entry, ...],
        *,
        pinned: bool,
        copied_text: str | None,
        pin_limit_reached: bool = False,
    ) -> None:
        cards = container.get_children()
        if [card.text for card in cards] != [entry.text for entry in entries]:
            for card in cards:
                card.destroy()
            for entry in entries:
                card = EntryCard(
                    entry,
                    pinned=pinned,
                    on_copy_back=self._on_copy_back,
                    on_pin=self._request_pin,
                    on_unpin=self._request_unpin,
                    on_delete=self._request_delete,
                    pin_limit_reached=pin_limit_reached,
                )
                container.pack_start(card, False, False, 0)
                card.show_all()
            cards = container.get_children()
        for card, entry in zip(cards, entries):
            card.set_confirmed(copied_text == entry.text)

    def _request_pin(self, text: str) -> None:
        defer(lambda: self._pin(text))

    def _request_unpin(self, text: str) -> None:
        defer(lambda: self._on_unpin(text))

    def _request_delete(self, text: str) -> None:
        defer(lambda: self._on_delete(text))

    def _pin(self, text: str) -> None:
        if not self._on_pin(text):
            self._show_notice(PIN_LIMIT_NOTICE)

    def _show_notice(self, message: str) -> None:
        self._notice.set_text(message)
        self._notice.show()
        if self._notice_source is not None:
            GLib.source_remove(self._notice_source)
        self._notice_source = GLib.timeout_add(NOTICE_MILLISECONDS, self._hide_notice)

    def _hide_notice(self) -> bool:
        self._notice_source = None
        self._notice.hide()
        return GLib.SOURCE_REMOVE
