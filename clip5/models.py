"""Domain snapshots shared by the controller and the HUD."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from . import constants


class CaptureResult(StrEnum):
    """What the history engine did with Captured text (values appear in the event log)."""

    CAPTURED = "captured"
    PROMOTED = "promoted"
    DUPLICATE_OF_PIN = "duplicate-of-pin"


class PinResult(StrEnum):
    """Whether a Pin was taken and, if not, why."""

    PINNED = "pinned"
    PIN_LIMIT = "pin-limit"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Entry:
    """A text value captured from the clipboard and when it was captured."""

    text: str
    captured_at: float
    pinned_at: float | None = None


@dataclass(frozen=True, slots=True)
class HistoryData:
    """One sanitized history document: Pins and Recents, newest first."""

    recents: tuple[Entry, ...] = ()
    pins: tuple[Entry, ...] = ()


@dataclass(frozen=True, slots=True)
class HUDState:
    """Everything the HUD needs to render one moment of Clip5."""

    recents: tuple[Entry, ...] = ()
    pins: tuple[Entry, ...] = ()
    paused: bool = False
    copied_text: str | None = None
    notice: str | None = None
    visible: bool = False
    pin_limit_reached: bool = False
    collapsed: bool = False
    recents_capacity: int = constants.RECENTS_CAPACITY
    pin_limit: int = constants.PINS_CAPACITY

    @property
    def count(self) -> int:
        return len(self.recents) + len(self.pins)
