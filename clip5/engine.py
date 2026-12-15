"""The Recents history model."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable

from . import constants
from .models import Entry


class HistoryEngine:
    """Holds Recents newest first, capped at the configured capacity.

    Deduplication is global and exact-match: capturing text that already has an
    Entry promotes it to the front as a fresh Entry with a new capture time.
    """

    def __init__(
        self,
        capacity: int = constants.RECENTS_CAPACITY,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._capacity = max(0, capacity)
        self._clock = clock
        self._recents: list[Entry] = []
        self._pins: list[Entry] = []

    def capture(self, text: str) -> Entry:
        self._recents = [entry for entry in self._recents if entry.text != text]
        entry = Entry(text=text, captured_at=self._clock())
        self._recents.insert(0, entry)
        del self._recents[self._capacity :]
        return entry

    def restore(self, recents: Iterable[Entry] = (), pins: Iterable[Entry] = ()) -> None:
        """Replace the history with sanitized entries, newest first."""
        self._pins = _unique(pins)[: constants.PINS_CAPACITY]
        pinned_text = {entry.text for entry in self._pins}
        self._recents = _unique(recents, excluded=pinned_text)[: self._capacity]

    def entries(self) -> tuple[Entry, ...]:
        return tuple(self._recents)

    def pins(self) -> tuple[Entry, ...]:
        return tuple(self._pins)


def _unique(entries: Iterable[Entry], excluded: set[str] | None = None) -> list[Entry]:
    seen = set(excluded or ())
    unique: list[Entry] = []
    for entry in entries:
        if entry.text in seen:
            continue
        seen.add(entry.text)
        unique.append(entry)
    return unique
