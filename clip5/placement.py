"""GTK-free HUD placement: monitors and events in, a move and a save decision out.

The window translates GTK monitors into rectangles, feeds events, applies the
move, runs the save timer and reports a successful save. Everything else,
including whether this is the first placement and the single "does the position
need saving?" check, lives here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from . import constants


@dataclass(frozen=True, slots=True)
class Rect:
    x: int
    y: int
    width: int
    height: int

    def contains(self, x: int, y: int) -> bool:
        return self.x <= x < self.x + self.width and self.y <= y < self.y + self.height


@dataclass(frozen=True, slots=True)
class Monitor:
    geometry: Rect
    workarea: Rect


class Event(Enum):
    # The window mapped, resized (including Pill collapse and expand) or the monitors changed.
    # The first one with a real size places the HUD; later ones keep it on screen.
    LAYOUT_CHANGED = "layout changed"
    MOVED = "moved"  # the user moved it and it settled


@dataclass(frozen=True, slots=True)
class Outcome:
    move_to: tuple[int, int] | None = None
    save: bool = False


def _clamp(x: int, y: int, size: tuple[int, int], area: Rect) -> tuple[int, int]:
    width, height = size
    max_x = max(area.x, area.x + area.width - width)
    max_y = max(area.y, area.y + area.height - height)
    return min(max(x, area.x), max_x), min(max(y, area.y), max_y)


class HudPlacement:
    """Decides where the HUD goes. State: placed or not, and the last saved position."""

    def __init__(self, remembered: tuple[int, int] | None = None) -> None:
        self._remembered = remembered
        self._last_saved = remembered
        self._placed = False

    def handle(
        self,
        event: Event,
        *,
        monitors: Sequence[Monitor] = (),
        primary: int = 0,
        size: tuple[int, int] = (0, 0),
        position: tuple[int, int] | None = None,
    ) -> Outcome:
        """React to ``event``. ``MOVED`` needs only ``position``, the window's current one."""
        if event is Event.MOVED:
            return self._settled(position) if self._placed and position is not None else Outcome()
        if not monitors or size[0] <= 1 or size[1] <= 1:
            return Outcome()
        if not self._placed:
            return self._first_map(monitors, primary, size)
        if position is None:
            return Outcome()
        target = self._clamped(position, monitors, primary, size)
        return Outcome(move_to=None if target == position else target)

    def _first_map(
        self, monitors: Sequence[Monitor], primary: int, size: tuple[int, int]
    ) -> Outcome:
        self._placed = True
        remembered = self._remembered
        if remembered is not None and _monitor_at_centre(remembered, monitors, size):
            return Outcome(move_to=self._clamped(remembered, monitors, primary, size))
        area = monitors[primary].workarea
        corner = (
            area.x + area.width - size[0] - constants.HUD_MARGIN,
            area.y + area.height - size[1] - constants.HUD_MARGIN,
        )
        return Outcome(move_to=_clamp(*corner, size, area))

    def _settled(self, position: tuple[int, int]) -> Outcome:
        return Outcome() if position == self._last_saved else Outcome(save=True)

    def saved(self, position: tuple[int, int]) -> None:
        """Record that ``position`` reached disk; an unconfirmed save is asked for again."""
        self._last_saved = position

    @staticmethod
    def _clamped(
        position: tuple[int, int],
        monitors: Sequence[Monitor],
        primary: int,
        size: tuple[int, int],
    ) -> tuple[int, int]:
        monitor = _monitor_at_centre(position, monitors, size) or monitors[primary]
        return _clamp(*position, size, monitor.workarea)


def _monitor_at_centre(
    position: tuple[int, int], monitors: Sequence[Monitor], size: tuple[int, int]
) -> Monitor | None:
    centre_x = position[0] + size[0] // 2
    centre_y = position[1] + size[1] // 2
    for monitor in monitors:
        if monitor.geometry.contains(centre_x, centre_y):
            return monitor
    return None
