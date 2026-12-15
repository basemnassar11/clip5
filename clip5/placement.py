"""GTK-free HUD placement: monitors and events in, a move and a save decision out.

The window translates GTK monitors into rectangles, feeds events, applies the
move and runs the save timer. Everything else, including the single "did the
position change?" check, lives here.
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
    FIRST_MAP = "first map"
    SIZE_CHANGED = "size changed"  # includes Pill collapse and expand
    MONITORS_CHANGED = "monitors changed"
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

    @property
    def placed(self) -> bool:
        return self._placed

    def handle(
        self,
        event: Event,
        *,
        monitors: Sequence[Monitor],
        primary: int,
        size: tuple[int, int],
        position: tuple[int, int] | None = None,
    ) -> Outcome:
        """React to ``event``; ``position`` is the window's current one (unused on first map)."""
        if event is Event.MOVED:
            return self._settled(position) if self._placed and position is not None else Outcome()
        if not monitors or size[0] <= 1 or size[1] <= 1:
            return Outcome()
        if event is Event.FIRST_MAP:
            return Outcome() if self._placed else self._first_map(monitors, primary, size)
        if not self._placed or position is None:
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
        if position == self._last_saved:
            return Outcome()
        self._last_saved = position
        return Outcome(save=True)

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
