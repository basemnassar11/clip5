"""Clipboard capture rules and adapter protocols.

This module is deliberately free of GTK imports so the Capture gate and the
Loop Guard can be exercised without a display.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol

from . import constants


class ClipboardMonitor(Protocol):
    """Delivers text payloads whenever the CLIPBOARD selection changes."""

    def start(self, on_text: Callable[[object], None]) -> None: ...

    def stop(self) -> None: ...


class ClipboardWriter(Protocol):
    """Owns the CLIPBOARD selection for Copy-back."""

    def write_text(self, text: str) -> None: ...


class CaptureGate:
    """Decides whether a clipboard payload is eligible to become an Entry."""

    def __init__(self, max_bytes: int = constants.MAX_ENTRY_BYTES) -> None:
        self._max_bytes = max_bytes

    def accepts(self, payload: object) -> bool:
        if not isinstance(payload, str) or not payload or payload.isspace():
            return False
        if "\x00" in payload:
            return False
        try:
            encoded = payload.encode("utf-8")
        except UnicodeEncodeError:
            return False
        return len(encoded) <= self._max_bytes


class LoopGuard:
    """Suppresses the first clipboard event caused by Clip5's own Copy-back."""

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

    def suppresses(self, text: str) -> bool:
        if self._text is None or text != self._text or self._recorded_at is None:
            return False
        elapsed = self._clock() - self._recorded_at
        self._clear()
        return elapsed <= self._window_seconds

    def _clear(self) -> None:
        self._text = None
        self._recorded_at = None
