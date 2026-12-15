"""The ClipController application service.

This is Clip5's single automated seam: clipboard text enters through an
injected monitor, Copy-back leaves through an injected writer, and callers
observe only the HUD snapshot and subscriber notifications.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeAlias

from . import constants
from .capture import CaptureGate, ClipboardMonitor, ClipboardWriter, LoopGuard
from .engine import HistoryEngine
from .models import HUDState

Scheduler: TypeAlias = Callable[[float, Callable[[], None]], object]


class ClipController:
    """Coordinates capture, Copy-back, the Loop Guard, and HUD state."""

    def __init__(
        self,
        *,
        monitor: ClipboardMonitor,
        clipboard: ClipboardWriter,
        engine: HistoryEngine,
        gate: CaptureGate | None = None,
        loop_guard: LoopGuard | None = None,
        schedule: Scheduler | None = None,
    ) -> None:
        self._monitor = monitor
        self._clipboard = clipboard
        self._engine = engine
        self._gate = gate if gate is not None else CaptureGate()
        self._loop_guard = loop_guard if loop_guard is not None else LoopGuard()
        self._schedule = schedule
        self._listeners: list[Callable[[HUDState], None]] = []
        self._copied_text: str | None = None
        self._visible = True
        self._started = False
        self._confirmation_serial = 0

    def start(self) -> None:
        if self._started:
            return
        self._monitor.start(self.on_clipboard_text)
        self._started = True

    def stop(self) -> None:
        if not self._started:
            return
        self._monitor.stop()
        self._started = False

    def on_clipboard_text(self, payload: object) -> None:
        if not isinstance(payload, str) or not self._gate.accepts(payload):
            return
        if self._loop_guard.suppresses(payload):
            return
        self._engine.capture(payload)
        self._notify()

    def copy_back(self, text: str) -> None:
        self._loop_guard.record(text)
        self._clipboard.write_text(text)
        self._copied_text = text
        self._confirmation_serial += 1
        serial = self._confirmation_serial
        if self._schedule is not None:
            self._schedule(
                constants.CONFIRMATION_SECONDS,
                lambda: self._expire_confirmation(serial),
            )
        self._notify()

    def clear_confirmation(self) -> None:
        self._expire_confirmation(self._confirmation_serial)

    def snapshot(self) -> HUDState:
        return HUDState(
            recents=self._engine.entries(),
            pins=(),
            paused=False,
            copied_text=self._copied_text,
            visible=self._visible,
        )

    def subscribe(self, listener: Callable[[HUDState], None]) -> Callable[[], None]:
        self._listeners.append(listener)

        def unsubscribe() -> None:
            try:
                self._listeners.remove(listener)
            except ValueError:
                pass

        return unsubscribe

    def _expire_confirmation(self, serial: int) -> None:
        if serial != self._confirmation_serial or self._copied_text is None:
            return
        self._copied_text = None
        self._notify()

    def _notify(self) -> None:
        state = self.snapshot()
        for listener in tuple(self._listeners):
            listener(state)
