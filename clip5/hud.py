"""GTK3 widgets that render a Clip5 HUDState.

Cards are monospace, show at most two ellipsized lines, expose the full text
as a tooltip, and copy their Entry back on a left click. The "Copied!"
confirmation lives inside the card so the list does not shift while it shows.
"""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, Gtk, Pango

from . import constants
from .models import Entry, HUDState

CARD_TEXT_MAX_CHARS = 36
PAUSE_TOOLTIP = "Stop capturing new clipboard text"
RESUME_TOOLTIP = "Resume capturing clipboard text"


def entry_count_label(count: int) -> str:
    return "1 entry" if count == 1 else f"{count} entries"


def _ignore_toggle_pause() -> None:
    return None


class EntryCard(Gtk.EventBox):
    """One clickable Entry card with an inline Copy-back confirmation."""

    def __init__(
        self,
        entry: Entry,
        *,
        on_copy_back: Callable[[str], None],
    ) -> None:
        super().__init__()
        self._text = entry.text
        self._on_copy_back = on_copy_back
        self.get_style_context().add_class("clip5-card")
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.set_tooltip_text(entry.text[: constants.TOOLTIP_MAX_CHARS])
        self.get_accessible().set_name(f"Copy {entry.text[:80]} to the clipboard")

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        text = Gtk.Label(label=entry.text, xalign=0.0, yalign=0.0)
        text.set_line_wrap(True)
        text.set_lines(2)
        text.set_ellipsize(Pango.EllipsizeMode.END)
        text.set_max_width_chars(CARD_TEXT_MAX_CHARS)
        text.set_hexpand(True)
        text.get_style_context().add_class("clip5-card-text")

        self._confirmation = Gtk.Label(label="Copied!", xalign=1.0, yalign=0.0)
        self._confirmation.set_no_show_all(True)
        self._confirmation.get_style_context().add_class("clip5-copied")

        row.pack_start(text, True, True, 0)
        row.pack_end(self._confirmation, False, False, 0)
        self.add(row)

        self.connect("button-release-event", self._on_button_release)
        self.connect("key-press-event", self._on_key_press)
        self.set_can_focus(True)

    @property
    def text(self) -> str:
        return self._text

    def set_confirmed(self, confirmed: bool) -> None:
        if confirmed:
            self._confirmation.show()
        else:
            self._confirmation.hide()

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


class HudView(Gtk.Box):
    """The HUD body rendered from a HUDState snapshot."""

    def __init__(
        self,
        on_copy_back: Callable[[str], None],
        on_drag_start: Callable[[object], bool] | None = None,
        on_toggle_pause: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.set_border_width(14)
        self._on_copy_back = on_copy_back
        self._on_toggle_pause = (
            on_toggle_pause if on_toggle_pause is not None else _ignore_toggle_pause
        )
        self._paused = False
        self._count = Gtk.Label(label=entry_count_label(0), xalign=1.0)
        self._count.set_hexpand(True)
        self._count.get_style_context().add_class("clip5-count")
        self._pause_indicator = self._build_pause_indicator()
        self._pause_button = self._build_pause_button()
        self._empty = self._build_empty_state()
        self._cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._cards.set_no_show_all(True)
        self.pack_start(self._build_header(self._count, on_drag_start), False, False, 0)
        self.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 0)
        self.pack_start(self._empty, False, False, 0)
        self.pack_start(self._cards, False, False, 0)
        self._empty.show()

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

    def _build_header(
        self,
        count: Gtk.Label,
        on_drag_start: Callable[[object], bool] | None,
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
        header.add(row)
        if on_drag_start is not None:
            header.connect("button-press-event", self._on_header_button_press, on_drag_start)
        return header

    @staticmethod
    def _on_header_button_press(
        _widget: Gtk.Widget,
        event: object,
        on_drag_start: Callable[[object], bool],
    ) -> bool:
        return on_drag_start(event)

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

    def render(self, state: HUDState) -> None:
        self._count.set_text(entry_count_label(state.count))
        self._render_pause(state.paused)
        self._sync_cards(state)
        if state.count == 0:
            self._cards.hide()
            self._empty.show()
            return
        self._empty.hide()
        self._cards.show()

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

    def _sync_cards(self, state: HUDState) -> None:
        cards = self._cards.get_children()
        if [card.text for card in cards] != [entry.text for entry in state.recents]:
            for card in cards:
                card.destroy()
            for entry in state.recents:
                card = EntryCard(entry, on_copy_back=self._on_copy_back)
                self._cards.pack_start(card, False, False, 0)
                card.show_all()
            cards = self._cards.get_children()
        for card, entry in zip(cards, state.recents):
            card.set_confirmed(state.copied_text == entry.text)
