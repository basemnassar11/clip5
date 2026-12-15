"""GTK-free HUD presentation: a HUDState in, everything the HUD shows out.

The widgets in ``hud``, ``hud_card`` and ``hud_pill`` only apply this
description, so what the HUD says is testable without a display. The Pin Limit
is not known here: the controller reports it as ``HUDState.pin_limit_reached``.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass, field

from . import constants
from .models import Entry, HUDState

PAUSE_TOOLTIP = "Stop capturing new clipboard text"
PREVIEW_MAX_CHARS = 400  # the row shows ~70; shaping all 64 KB of an Entry is wasted work
LINE_SEPARATOR = "\u2028"
ROW_LINE_CHARS = 36  # the Entry label's width in characters
RESUME_TOOLTIP = "Resume capturing clipboard text"


@dataclass(frozen=True, slots=True)
class CardView:
    """One Entry card. Equal descriptions need no rebuild."""

    text: str
    pinned: bool
    pin_enabled: bool
    pin_tooltip: str
    # Excluded from equality: Copied! must update the clicked card in place,
    # never destroy it.
    confirmed: bool = field(default=False, compare=False)


@dataclass(frozen=True, slots=True)
class HudPresentation:
    pins: tuple[CardView, ...]
    recents: tuple[CardView, ...]
    count_label: str
    empty: bool
    clear_enabled: bool
    paused: bool
    pause_label: str
    pause_tooltip: str
    pause_name: str
    pill_count: str
    pill_name: str
    notice: str | None
    collapsed: bool


def entry_preview(text: str) -> str:
    """The text a two-line row shows: blank edges dropped, tabs expanded, one paragraph.

    Pango caps lines per paragraph, so every newline would start a fresh pair
    of lines. U+2028 breaks the line but keeps one paragraph, so the row's cap
    holds and the Entry keeps its line structure.
    """
    lines = textwrap.dedent(text[: PREVIEW_MAX_CHARS * 2].expandtabs(4)).splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    # A separator on the ellipsized line draws as a taller fallback ↵, so a
    # first line that wraps travels alone.
    # ponytail: counts characters, not pixels; with Large Text a near-full first line may still show ↵.
    keep = 1 if len(lines[0]) > ROW_LINE_CHARS else 2 if lines else 0
    shown = [line.rstrip() for line in lines[:keep]]
    if len(lines) > keep:
        shown[-1] += " …"
    return LINE_SEPARATOR.join(shown)[:PREVIEW_MAX_CHARS]


def entry_count_label(count: int) -> str:
    return "1 entry" if count == 1 else f"{count} entries"


def present(state: HUDState) -> HudPresentation:
    paused = state.paused
    pill_parts = [f"{constants.APP_NAME}, {entry_count_label(state.count)}"]
    if paused:
        pill_parts.append("recording paused")
    pill_parts.append("click to expand, drag to move")
    return HudPresentation(
        pins=tuple(_card(entry, True, state) for entry in state.pins),
        recents=tuple(_card(entry, False, state) for entry in state.recents),
        count_label=entry_count_label(state.count),
        empty=state.count == 0,
        clear_enabled=state.count > 0,
        paused=paused,
        pause_label="Resume" if paused else "Pause",
        pause_tooltip=RESUME_TOOLTIP if paused else PAUSE_TOOLTIP,
        pause_name="Resume clipboard recording" if paused else "Pause clipboard recording",
        pill_count=str(state.count),
        pill_name=", ".join(pill_parts),
        notice=state.notice,
        collapsed=state.collapsed,
    )


def exceeds_drag_threshold(dx: float, dy: float) -> bool:
    """Whether pointer movement since the press is a drag, not a click."""
    threshold = constants.PILL_DRAG_THRESHOLD
    return dx * dx + dy * dy >= threshold * threshold


def _card(entry: Entry, pinned: bool, state: HUDState) -> CardView:
    confirmed = state.copied_text == entry.text
    if pinned:
        return CardView(entry.text, True, True, "Unpin this entry", confirmed)
    if state.pin_limit_reached:
        return CardView(entry.text, False, False, constants.PIN_LIMIT_NOTICE, confirmed)
    return CardView(entry.text, False, True, "Pin this entry", confirmed)
