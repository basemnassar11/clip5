"""Domain snapshots shared by the controller and the HUD."""

from __future__ import annotations

from dataclasses import dataclass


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
    visible: bool = True
    pins_full: bool = False
    collapsed: bool = False

    @property
    def count(self) -> int:
        return len(self.recents) + len(self.pins)
