"""GTK-free HUD presentation: a HUDState in, everything the HUD shows out.

The widgets in ``hud``, ``hud_card`` and ``hud_pill`` only apply this
description, so what the HUD says is testable without a display. The Pin Limit
is not known here: the controller reports it as ``HUDState.pins_full``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import constants
from .models import Entry, HUDState

PAUSE_TOOLTIP = "Stop capturing new clipboard text"
RESUME_TOOLTIP = "Resume capturing clipboard text"
PIN_LIMIT_NOTICE = "Pin limit reached"
COPY_FAILED_NOTICE = "Copy failed"


@dataclass(frozen=True, slots=True)
class CardView:
    """One Entry card. Equal descriptions need no rebuild."""

    text: str
    pinned: bool
    pin_enabled: bool
    pin_tooltip: str
    pin_name: str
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
        notice=COPY_FAILED_NOTICE if state.copy_error else None,
        collapsed=state.collapsed,
    )


def exceeds_drag_threshold(dx: float, dy: float) -> bool:
    """Whether pointer movement since the press is a drag, not a click."""
    threshold = constants.PILL_DRAG_THRESHOLD
    return dx * dx + dy * dy >= threshold * threshold


def _card(entry: Entry, pinned: bool, state: HUDState) -> CardView:
    confirmed = state.copied_text == entry.text
    if pinned:
        return CardView(entry.text, True, True, "Unpin this entry", "Unpin this entry", confirmed)
    if state.pins_full:
        return CardView(
            entry.text, False, False, PIN_LIMIT_NOTICE, PIN_LIMIT_NOTICE, confirmed
        )
    return CardView(entry.text, False, True, "Pin this entry", "Pin this entry", confirmed)
