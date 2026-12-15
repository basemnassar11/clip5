"""The Pins and Recents history model."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import replace

from . import constants
from .models import CaptureResult, Entry, PinResult


class HistoryEngine:
    """Holds Pins and Recents newest first, capped at the Recents Capacity; the Pin Limit refuses new Pins.

    Deduplication is global and exact-match: capturing text that already has an
    Entry promotes a Recent to the front as a fresh Entry, while a Pin is left
    untouched and no Recent is added. Pins never consume Recents slots and are
    only evicted when the user unpins or deletes them.
    """

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        *,
        recents_capacity: int = constants.RECENTS_CAPACITY,
        pin_limit: int = constants.PINS_CAPACITY,
    ) -> None:
        self._clock = clock
        self.recents_capacity = recents_capacity
        self.pin_limit = pin_limit
        self._recents: list[Entry] = []
        self._pins: list[Entry] = []

    def capture(self, text: str) -> CaptureResult:
        """Add text as the newest Recent and report what happened."""
        if _find(self._pins, text) is not None:
            return CaptureResult.DUPLICATE_OF_PIN
        known = _index(self._recents, text) is not None
        self._recents = [entry for entry in self._recents if entry.text != text]
        entry = Entry(text=text, captured_at=self._clock())
        self._recents.insert(0, entry)
        del self._recents[self.recents_capacity :]
        return CaptureResult.PROMOTED if known else CaptureResult.CAPTURED

    def pin(self, text: str) -> PinResult:
        """Move a Recent into Pins; refuse at the Pin Limit or when unknown."""
        if _find(self._pins, text) is not None:
            return PinResult.PINNED
        index = _index(self._recents, text)
        if index is None:
            return PinResult.UNKNOWN
        if self.pin_limit_reached:
            return PinResult.PIN_LIMIT
        entry = replace(self._recents.pop(index), pinned_at=self._clock())
        self._pins.insert(0, entry)
        return PinResult.PINNED

    def unpin(self, text: str) -> bool:
        """Return a Pin to the front of Recents, evicting the oldest if full."""
        index = _index(self._pins, text)
        if index is None:
            return False
        entry = replace(self._pins.pop(index), pinned_at=None)
        self._recents = [item for item in self._recents if item.text != text]
        self._recents.insert(0, entry)
        del self._recents[self.recents_capacity :]
        return True

    def delete(self, text: str) -> bool:
        """Remove an Entry from whichever section holds it."""
        before = len(self._recents) + len(self._pins)
        self._recents = [entry for entry in self._recents if entry.text != text]
        self._pins = [entry for entry in self._pins if entry.text != text]
        return len(self._recents) + len(self._pins) != before

    def clear(self) -> bool:
        """Empty Pins and Recents, reporting whether anything was removed."""
        if not self._recents and not self._pins:
            return False
        self._recents = []
        self._pins = []
        return True

    def restore(self, recents: Iterable[Entry] = (), pins: Iterable[Entry] = ()) -> None:
        """Replace the history from eligible entries: the one owner of the restore policy.

        Deduplication keeps text that is both a Pin and a Recent only as a Pin; each
        Recents keep the newest Recents Capacity; every Pin is kept, even over the
        Pin Limit, which then refuses new Pins. A missing pin time becomes the capture time.
        """
        self._pins = [
            replace(entry, pinned_at=entry.pinned_at if entry.pinned_at is not None else entry.captured_at)
            for entry in _unique(pins)
        ]
        pinned_text = {entry.text for entry in self._pins}
        self._recents = [
            replace(entry, pinned_at=None)
            for entry in _unique(recents, excluded=pinned_text)[: self.recents_capacity]
        ]

    @property
    def pin_limit_reached(self) -> bool:
        """Whether the Pin Limit is reached, so another Pin would be refused."""
        return len(self._pins) >= self.pin_limit

    def entries(self) -> tuple[Entry, ...]:
        return tuple(self._recents)

    def pins(self) -> tuple[Entry, ...]:
        return tuple(self._pins)


def _index(entries: list[Entry], text: str) -> int | None:
    for index, entry in enumerate(entries):
        if entry.text == text:
            return index
    return None


def _find(entries: list[Entry], text: str) -> Entry | None:
    index = _index(entries, text)
    return None if index is None else entries[index]


def _unique(entries: Iterable[Entry], excluded: set[str] | None = None) -> list[Entry]:
    seen = set(excluded or ())
    unique: list[Entry] = []
    for entry in entries:
        if entry.text in seen:
            continue
        seen.add(entry.text)
        unique.append(entry)
    return unique
