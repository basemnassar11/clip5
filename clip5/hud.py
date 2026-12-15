"""GTK3 widgets that render a Clip5 HUDState.

The HUD is a rack of ten numbered hooks: five Pins above five Recents. Every
hook is always drawn, so the panel keeps one height and empty hooks show the
limit. The hook rows (``hud_card``) and the Pill (``hud_pill``) live in their
own modules; this one is the HUD view that composes them. Clear All sits in
the HUD footer beside the temporary Pin Limit notice, and the header's collapse
control swaps the expanded HUD for the Pill.
"""

from __future__ import annotations

from typing import Any

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, Gtk, Pango

from . import constants
from .controller import ClipController
from .hud_card import INSET, EmptyHook, EntryCard, defer, icon_button
from .hud_pill import DragStart, PillView
from .hud_presentation import (
    PAUSE_TOOLTIP,
    CardView,
    HudPresentation,
    entry_count_label,
    present,
)
from .models import HUDState

COLLAPSE_TOOLTIP = "Collapse to the pill"
EMPTY_HOOK_LABEL = ""  # the dashed plate already says empty; only the first-run hint speaks
FIRST_RUN_LABEL = "Copy any text and it lands here"


class HudView(Gtk.Box):
    """The HUD body rendered from a HUDState snapshot."""

    def __init__(
        self,
        controller: ClipController,
        *,
        on_drag_start: DragStart | None = None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._controller = controller
        self._paused = False
        self._pause_indicator = self._build_pause_indicator()
        self._pause_button = self._build_pause_button()
        self._collapse_button = self._build_collapse_button()

        self._count = Gtk.Label(label=entry_count_label(0), xalign=0.0)
        self._count.set_hexpand(True)
        self._count.get_style_context().add_class("clip5-count")

        self._pins_fill, self._pins_box = self._build_hooks()
        self._recents_fill, self._recents_box = self._build_hooks()
        self._notice = self._build_notice()
        self._clear_button = self._build_clear_button()

        self._body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        for part in (
            self._build_header(self._count, on_drag_start),
            Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),
            self._build_section_label("Pins", self._pins_fill, "clip5-section-pins"),
            self._pins_box,
            self._build_section_label("Recents", self._recents_fill),
            self._recents_box,
            Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),
            self._build_footer(),
        ):
            self._body.pack_start(part, False, False, 0)

        self._pill = PillView(controller, on_drag_start=on_drag_start)
        self._pill.set_no_show_all(True)
        self.pack_start(self._body, True, True, 0)
        self.pack_start(self._pill, False, False, 0)

    def apply_collapsed(self, collapsed: bool) -> None:
        """Show the Pill or the expanded HUD, as the snapshot says."""
        self._body.set_visible(not collapsed)
        self._pill.set_visible(collapsed)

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
        button.set_size_request(64, -1)  # fits "Resume", so the header never shifts
        button.get_style_context().add_class("clip5-pause-button")
        button.get_accessible().set_name("Pause clipboard recording")
        button.connect("clicked", self._on_pause_clicked)
        return button

    def _on_pause_clicked(self, _button: Gtk.Button) -> None:
        self._controller.toggle_pause()

    def _build_collapse_button(self) -> Gtk.Button:
        button = icon_button(
            "pan-down-symbolic",
            COLLAPSE_TOOLTIP,
            lambda: defer(self._controller.collapse),
            "clip5-collapse",
        )
        button.get_accessible().set_name("Collapse the HUD to the pill")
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
        row.set_margin_start(INSET)
        row.set_margin_end(8)
        row.set_margin_top(8)
        row.set_margin_bottom(8)
        title = Gtk.Label(label=constants.APP_NAME, xalign=0.0)
        title.get_style_context().add_class("clip5-title")
        row.pack_start(title, False, False, 0)
        row.pack_start(count, True, True, 0)
        row.pack_start(self._pause_indicator, False, False, 0)
        row.pack_end(self._pause_button, False, False, 0)
        row.pack_end(self._collapse_button, False, False, 0)
        header.add(row)
        if on_drag_start is not None:
            header.connect("button-press-event", self._on_header_button_press, on_drag_start)
        return header

    @staticmethod
    def _build_hooks() -> tuple[Gtk.Label, Gtk.Box]:
        fill = Gtk.Label(label="", xalign=1.0)
        fill.get_style_context().add_class("clip5-section-fill")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        box.get_style_context().add_class("clip5-hooks")
        return fill, box

    @staticmethod
    def _build_section_label(title: str, fill: Gtk.Label, *classes: str) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_margin_start(INSET)
        row.set_margin_end(INSET)
        row.set_margin_top(12)  # more air above a section than below it
        row.set_margin_bottom(4)
        label = Gtk.Label(label=title.upper(), xalign=0.0)
        context = label.get_style_context()
        for name in ("clip5-section", *classes):
            context.add_class(name)
        row.pack_start(label, False, False, 0)
        row.pack_end(fill, False, False, 0)
        return row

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

    def _build_notice(self) -> Gtk.Label:
        notice = Gtk.Label(label="", xalign=0.0)
        notice.set_ellipsize(Pango.EllipsizeMode.END)  # a long Notice never widens the HUD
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
        button.connect("clicked", lambda _button: defer(self._controller.clear_all))
        return button

    def _build_footer(self) -> Gtk.Box:
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        footer.set_margin_start(INSET)
        footer.set_margin_end(8)
        footer.set_margin_top(8)
        footer.set_margin_bottom(8)
        footer.pack_start(self._notice, True, True, 0)
        footer.pack_end(self._clear_button, False, False, 0)
        return footer

    def render(self, state: HUDState) -> None:
        shown = present(state)
        self._count.set_text(shown.count_label)
        self._render_pause(shown)
        pin_limit, capacity = state.pin_limit, state.recents_capacity
        self._sync_hooks(self._pins_box, shown.pins, pin_limit, EMPTY_HOOK_LABEL)
        first_hook = FIRST_RUN_LABEL if shown.empty else EMPTY_HOOK_LABEL
        self._sync_hooks(self._recents_box, shown.recents, capacity, first_hook)
        self._pins_fill.set_text(f"{len(shown.pins)} / {pin_limit}")
        self._recents_fill.set_text(f"{len(shown.recents)} / {capacity}")
        self._clear_button.set_sensitive(shown.clear_enabled)
        self._pill.render(shown)
        self.apply_collapsed(shown.collapsed)
        self._notice.set_text(shown.notice or "")
        self._notice.set_visible(shown.notice is not None)

    def _render_pause(self, shown: HudPresentation) -> None:
        if shown.paused == self._paused:
            return
        self._paused = shown.paused
        self._pause_button.set_label(shown.pause_label)
        self._pause_button.set_tooltip_text(shown.pause_tooltip)
        self._pause_button.get_accessible().set_name(shown.pause_name)
        self._pause_indicator.set_visible(shown.paused)

    def _sync_hooks(
        self,
        container: Gtk.Box,
        views: tuple[CardView, ...],
        capacity: int,
        first_empty_label: str,
    ) -> None:
        """Rebuild a section's hooks only when what they hold has changed."""
        keys: list[tuple[int, CardView | str]] = [(n, view) for n, view in enumerate(views, start=1)]
        for n in range(len(views) + 1, capacity + 1):
            keys.append((n, first_empty_label if n == 1 else EMPTY_HOOK_LABEL))
        rows: list[Any] = container.get_children()  # EntryCard and EmptyHook rows
        if [row.key for row in rows] != keys:
            focused = next((i for i, row in enumerate(rows) if row.is_focus()), None)
            for row in rows:
                row.destroy()
            for number, held in keys:
                if isinstance(held, CardView):
                    row = EntryCard(number, held, self._controller)
                else:
                    row = EmptyHook(number, held)
                container.pack_start(row, False, False, 0)
                row.show_all()
            rows = container.get_children()
            if focused is not None:
                # Keep a keyboard user's place: the card now at that hook, else the last Entry.
                cards = [row for row in rows if isinstance(row, EntryCard)]
                if cards:
                    cards[min(focused, len(cards) - 1)].grab_focus()
        for row, view in zip(rows, views):
            row.set_confirmed(view.confirmed)
