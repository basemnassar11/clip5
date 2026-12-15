"""The Recents history model."""

from __future__ import annotations

import time
from collections.abc import Callable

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

    def capture(self, text: str) -> Entry:
        self._recents = [entry for entry in self._recents if entry.text != text]
        entry = Entry(text=text, captured_at=self._clock())
        self._recents.insert(0, entry)
        del self._recents[self._capacity :]
        return entry

    def entries(self) -> tuple[Entry, ...]:
        return tuple(self._recents)
