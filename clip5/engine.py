"""The Recents history model."""

from __future__ import annotations

import time
from collections.abc import Callable

from . import constants
from .models import Entry


class HistoryEngine:
    """Holds Recents newest first, capped at the configured capacity.

    Ticket #5 extends this module with exact-match Deduplication and promotion.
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
        entry = Entry(text=text, captured_at=self._clock())
        self._recents.insert(0, entry)
        del self._recents[self._capacity :]
        return entry

    def entries(self) -> tuple[Entry, ...]:
        return tuple(self._recents)
