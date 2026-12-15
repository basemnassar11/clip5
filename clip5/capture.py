"""Clipboard Capture: adapter protocols, Entry eligibility, Loop Guard and the
Capture decision sequence.

This module is deliberately free of GTK imports; it is exercised through the
controller without a display.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol

from dataclasses import dataclass
from enum import StrEnum

from . import constants
from .engine import HistoryEngine
from .models import CaptureResult
from .sensitive import SensitiveFilter


class ClipboardMonitor(Protocol):
    """Delivers text payloads whenever the CLIPBOARD selection changes."""

    def start(self, on_text: Callable[[object], None]) -> None: ...

    def stop(self) -> None: ...


class ClipboardWriter(Protocol):
    """Owns the CLIPBOARD selection for Copy-back."""

    def write_text(self, text: str) -> None: ...


def is_eligible(payload: object) -> bool:
    """The one Entry eligibility rule, shared by Capture and history restore."""
    if not isinstance(payload, str) or not payload or payload.isspace():
        return False
    if "\x00" in payload:
        return False
    try:
        encoded = payload.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return len(encoded) <= constants.MAX_ENTRY_BYTES


class LoopGuard:
    """Suppresses the clipboard event caused by Clip5's own Copy-back.

    The next clipboard event of any kind consumes the armed record, so a later
    copy of the same text is never mistaken for the echo.
    """

    def __init__(
        self,
        window_seconds: float = constants.LOOP_GUARD_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._window_seconds = window_seconds
        self._clock = clock
        self._text: str | None = None
        self._recorded_at: float | None = None

    def record(self, text: str) -> None:
        self._text = text
        self._recorded_at = self._clock()

    def disarm(self) -> None:
        self._clear()

    def suppresses(self, payload: object) -> bool:
        """Consume the armed record on any event; only a matching one in the window is suppressed."""
        if self._text is None or self._recorded_at is None:
            return False
        matches = payload == self._text
        elapsed = self._clock() - self._recorded_at
        self._clear()
        return matches and elapsed <= self._window_seconds

    def _clear(self) -> None:
        self._text = None
        self._recorded_at = None


class OutcomeKind(StrEnum):
    CAPTURED = "captured"
    PROMOTED = "promoted"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class CaptureOutcome:
    """What one clipboard event came to."""

    kind: OutcomeKind
    reason: str | None = None  # why it was skipped; never the clipboard text


class Capture:
    """Decides every clipboard event: Loop Guard, Pause, eligibility, Sensitive Filter, Deduplication."""

    def __init__(
        self,
        engine: HistoryEngine,
        sensitive_filter: SensitiveFilter,
        loop_guard: LoopGuard,
    ) -> None:
        self._engine = engine
        self._filter = sensitive_filter
        self._loop_guard = loop_guard

    def arm(self, text: str) -> None:
        """A Copy-back is about to write text; its echo must not be Captured."""
        self._loop_guard.record(text)

    def disarm(self) -> None:
        """The Copy-back write failed, so there will be no echo."""
        self._loop_guard.disarm()

    def decide(self, payload: object, *, paused: bool) -> CaptureOutcome:
        # The Loop Guard goes first so an echo is consumed even while paused.
        if self._loop_guard.suppresses(payload):
            return _skipped("loop-guard")
        if paused:
            return _skipped("pause")
        if not is_eligible(payload):
            return _skipped("ineligible")
        assert isinstance(payload, str)
        if self._filter.is_sensitive(payload):
            return _skipped("sensitive")
        result = self._engine.capture(payload)
        if result is CaptureResult.DUPLICATE_OF_PIN:
            return _skipped(result)
        return CaptureOutcome(OutcomeKind(result))


def _skipped(reason: str) -> CaptureOutcome:
    return CaptureOutcome(OutcomeKind.SKIPPED, reason)
