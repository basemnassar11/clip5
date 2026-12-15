"""The ClipController application service.

This is Clip5's single automated seam: clipboard text enters through an
injected monitor, Copy-back leaves through an injected writer, history is
restored and saved through an injected store, and callers observe only the HUD
snapshot and subscriber notifications.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeAlias

from . import constants
from .capture import CaptureGate, ClipboardMonitor, ClipboardWriter, LoopGuard
from .engine import HistoryEngine
from .models import HUDState
from .sensitive import SensitiveFilter
from .storage import HistoryStore

Scheduler: TypeAlias = Callable[[float, Callable[[], None]], object]


class ClipController:
    """Coordinates capture, Copy-back, the Loop Guard, persistence, and HUD state."""

    def __init__(
        self,
        *,
        monitor: ClipboardMonitor,
        clipboard: ClipboardWriter,
        engine: HistoryEngine,
        gate: CaptureGate | None = None,
        loop_guard: LoopGuard | None = None,
        filter: SensitiveFilter | None = None,
        schedule: Scheduler | None = None,
        store: HistoryStore | None = None,
        event_log: Callable[[str], None] | None = None,
    ) -> None:
        self._monitor = monitor
        self._clipboard = clipboard
        self._engine = engine
        self._gate = gate if gate is not None else CaptureGate()
        self._loop_guard = loop_guard if loop_guard is not None else LoopGuard()
        self._filter = filter if filter is not None else SensitiveFilter()
        self._schedule = schedule
        self._store = store
        self._event_log = event_log
        self._listeners: list[Callable[[HUDState], None]] = []
        self._copied_text: str | None = None
        self._copy_error = False
        self._visible = False
        self._paused = False
        self._started = False
        self._confirmation_serial = 0
        self._history_dirty = False
        self._save_serial = 0

    def start(self) -> None:
        if self._started:
            return
        restored = self._restore_history()
        self._monitor.start(self.on_clipboard_text)
        self._started = True
        if restored:
            self._notify()

    def stop(self) -> None:
        if self._started:
            self._monitor.stop()
            self._started = False
        self.flush()

    def flush(self) -> None:
        """Write pending history immediately."""
        self._save_now()

    def pause(self) -> None:
        """Stop Capturing new clipboard text for the rest of the session."""
        if self._paused:
            return
        self._paused = True
        self._notify()

    def resume(self) -> None:
        """Allow Capture again without reading the current clipboard."""
        if not self._paused:
            return
        self._paused = False
        self._notify()

    def toggle_pause(self) -> None:
        if self._paused:
            self.resume()
        else:
            self.pause()

    def show(self) -> None:
        """Make the HUD visible without touching Capture."""
        if self._visible:
            return
        self._visible = True
        self._notify()

    def hide(self) -> None:
        """Hide the HUD; the clipboard monitor keeps running."""
        if not self._visible:
            return
        self._visible = False
        self._notify()

    def toggle_visible(self) -> None:
        """Flip HUD visibility, so a cold toggle shows the HUD."""
        if self._visible:
            self.hide()
        else:
            self.show()

    def on_clipboard_text(self, payload: object) -> None:
        if self._paused:
            return self._record("capture-skipped:pause")
        if not isinstance(payload, str) or not self._gate.accepts(payload):
            return self._record("capture-skipped:gate")
        if self._filter.is_sensitive(payload):
            return self._record("capture-skipped:sensitive-filter")
        if self._loop_guard.suppresses(payload):
            return self._record("capture-skipped:loop-guard")
        if not self._engine.capture(payload):
            return
        self._history_changed()

    def pin(self, text: str) -> bool:
        """Protect an Entry from eviction, reporting whether the Pin was taken."""
        if not self._engine.pin(text):
            return False
        self._history_changed()
        return True

    def unpin(self, text: str) -> bool:
        """Return a Pin to the front of Recents."""
        if not self._engine.unpin(text):
            return False
        self._history_changed()
        return True

    def delete(self, text: str) -> bool:
        """Remove one Entry from Pins or Recents."""
        if not self._engine.delete(text):
            return False
        self._history_changed()
        return True

    def clear_all(self) -> None:
        """Remove every Entry from Pins and Recents."""
        if self._engine.clear():
            self._history_changed()

    def copy_back(self, text: str) -> None:
        self._loop_guard.record(text)
        try:
            self._clipboard.write_text(text)
        except Exception:
            self._copied_text = None
            self._copy_error = True
            if self._schedule is not None:
                self._schedule(constants.CONFIRMATION_SECONDS, self._clear_copy_error)
            self._notify()
            return
        self._copy_error = False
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
        self._copy_error = False
        self._expire_confirmation(self._confirmation_serial)

    def snapshot(self) -> HUDState:
        return HUDState(
            recents=self._engine.entries(),
            pins=self._engine.pins(),
            paused=self._paused,
            copied_text=self._copied_text,
            copy_error=self._copy_error,
            visible=self._visible,
            pins_full=self._engine.pins_full,
        )

    def subscribe(self, listener: Callable[[HUDState], None]) -> Callable[[], None]:
        self._listeners.append(listener)

        def unsubscribe() -> None:
            try:
                self._listeners.remove(listener)
            except ValueError:
                pass

        return unsubscribe

    def _history_changed(self) -> None:
        self._history_dirty = True
        self._schedule_save()
        self._notify()

    def _restore_history(self) -> bool:
        if self._store is None:
            return False
        history = self._store.load()
        self._engine.restore(history.recents, history.pins)
        return bool(history.recents or history.pins)

    def _schedule_save(self) -> None:
        if self._store is None:
            return
        if self._schedule is None:
            self._save_now()
            return
        self._save_serial += 1
        serial = self._save_serial
        self._schedule(
            constants.SAVE_DEBOUNCE_SECONDS,
            lambda: self._debounced_save(serial),
        )

    def _debounced_save(self, serial: int) -> None:
        if serial != self._save_serial:
            return
        self._save_now()

    def _save_now(self) -> None:
        self._save_serial += 1
        if self._store is None or not self._history_dirty:
            return
        try:
            self._store.save(self._engine.entries(), self._engine.pins())
        except OSError:
            return
        self._history_dirty = False

    def _expire_confirmation(self, serial: int) -> None:
        if serial != self._confirmation_serial or self._copied_text is None:
            return
        self._copied_text = None
        self._notify()

    def _clear_copy_error(self) -> None:
        if not self._copy_error:
            return
        self._copy_error = False
        self._notify()

    def _record(self, event: str) -> None:
        """Report a content-free decision; never the text behind it."""
        if self._event_log is not None:
            self._event_log(event)

    def _notify(self) -> None:
        state = self.snapshot()
        for listener in tuple(self._listeners):
            listener(state)
