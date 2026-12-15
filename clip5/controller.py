"""The ClipController application service.

This is Clip5's single automated seam: clipboard text enters through an
injected monitor, Copy-back leaves through an injected writer, history is
restored and saved through an injected store, and callers observe only the HUD
snapshot and subscriber notifications.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import TypeAlias

from . import constants
from .archive import Archive
from .capture import Capture, ClipboardMonitor, ClipboardWriter, LoopGuard, OutcomeKind
from .config import Config
from .engine import HistoryEngine
from .models import CaptureResult, HUDState, PinResult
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
        store: HistoryStore,
        schedule: Scheduler,
        event_log: Callable[[str], None] | None,
        config: Config,
        wall_clock: Callable[[], float],
        monotonic_clock: Callable[[], float],
        archive_path: Path,
    ) -> None:
        """Take only real adapters, configuration and two clocks.

        The wall clock stamps Entries; the monotonic clock times the Loop Guard
        window. The in-process parts are built here, not injected, including
        the Archive at ``archive_path``, which is touched only when enabled.
        """
        self._monitor = monitor
        self._clipboard = clipboard
        self._engine = HistoryEngine(
            clock=wall_clock,
            recents_capacity=config.recents_capacity,
            pin_limit=config.pin_limit,
        )
        self._filter = SensitiveFilter(
            enabled=config.sensitive_filter_enabled,
            patterns=config.filter_patterns,
        )
        self._capture = Capture(self._engine, self._filter, LoopGuard(clock=monotonic_clock))
        self._wall_clock = wall_clock
        self._archive_path = archive_path
        self._archive = (
            Archive(archive_path, config.archive_max_records) if config.archive_enabled else None
        )
        self._schedule = schedule
        self._store = store
        self._event_log = event_log
        self._listeners: list[Callable[[HUDState], None]] = []
        self._copied_text: str | None = None
        self._notice: str | None = None
        self._notice_serial = 0
        self._visible = False
        self._collapsed = False
        self._paused = False
        self._started = False
        self._confirmation_serial = 0
        self._history_dirty = False
        self._save_serial = 0

    @property
    def invalid_filter_pattern_count(self) -> int:
        return self._filter.invalid_pattern_count

    def start(self) -> None:
        if self._started:
            return
        restored = self._restore_history()
        self._archive_safely(Archive.open)
        self._monitor.start(self.on_clipboard_text)
        self._started = True
        if restored:
            self._notify()

    def stop(self) -> None:
        if self._started:
            self._monitor.stop()
            self._started = False
        self.flush()
        if self._archive is not None:
            self._archive.close()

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

    def collapse(self) -> None:
        """Swap the HUD for the Pill; the choice lasts for the session."""
        self._set_collapsed(True)

    def expand(self) -> None:
        """Swap the Pill for the expanded HUD."""
        self._set_collapsed(False)

    def _set_collapsed(self, collapsed: bool) -> None:
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        self._notify()

    def on_clipboard_text(self, payload: object) -> None:
        outcome = self._capture.decide(payload, paused=self._paused)
        repeat_of_pin = outcome.reason == CaptureResult.DUPLICATE_OF_PIN
        if outcome.kind is not OutcomeKind.SKIPPED or repeat_of_pin:
            # Every Capture is archived, including a repeat of a Pin that the HUD ignores.
            assert isinstance(payload, str)
            now = self._wall_clock()
            self._archive_safely(lambda archive: archive.record(payload, now))
        if outcome.kind is OutcomeKind.SKIPPED:
            return self._record(f"capture-skipped:{outcome.reason}")
        self._history_changed()

    def pin(self, text: str) -> bool:
        """Protect an Entry from eviction, reporting whether the Pin was taken."""
        result = self._engine.pin(text)
        if result is PinResult.PIN_LIMIT:
            self._set_notice(constants.PIN_LIMIT_NOTICE)
        if result is not PinResult.PINNED:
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

    def copy_back(self, text: str) -> bool:
        """Write an Entry to the clipboard, reporting whether the write succeeded."""
        self._capture.arm(text)
        try:
            self._clipboard.write_text(text)
        except Exception:
            self._capture.disarm()
            self._copied_text = None
            self._set_notice(constants.COPY_FAILED_NOTICE)
            return False
        self._clear_notice(notify=False)  # the notification below covers it
        self._copied_text = text
        self._confirmation_serial += 1
        serial = self._confirmation_serial
        self._schedule(
            constants.CONFIRMATION_SECONDS,
            lambda: self._expire_confirmation(serial),
        )
        self._notify()
        return True

    def copy_archived(self, record_id: int) -> bool:
        """Copy-back an archived record's text, enabled or not; False when it is unknown or the write fails."""
        reader = Archive(self._archive_path)
        try:
            record = reader.get(record_id)
        except sqlite3.Error as error:
            self._record(f"archive-failed:{type(error).__name__}")
            return False
        finally:
            reader.close()
        return record is not None and self.copy_back(record.text)

    def clear_confirmation(self) -> None:
        self._clear_notice()
        self._expire_confirmation(self._confirmation_serial)

    def snapshot(self) -> HUDState:
        return HUDState(
            recents=self._engine.entries(),
            pins=self._engine.pins(),
            paused=self._paused,
            copied_text=self._copied_text,
            notice=self._notice,
            visible=self._visible,
            pin_limit_reached=self._engine.pin_limit_reached,
            collapsed=self._collapsed,
            recents_capacity=self._engine.recents_capacity,
            pin_limit=self._engine.pin_limit,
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
        history = self._store.load()
        self._engine.restore(history.recents, history.pins)
        return bool(history.recents or history.pins)

    def _schedule_save(self) -> None:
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
        if not self._history_dirty:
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

    def _set_notice(self, text: str) -> None:
        """Show a Notice; the serial keeps an older timer from clearing a newer one."""
        self._notice = text
        self._notice_serial += 1
        serial = self._notice_serial
        self._schedule(constants.NOTICE_SECONDS, lambda: self._expire_notice(serial))
        self._notify()

    def _clear_notice(self, *, notify: bool = True) -> None:
        if self._notice is None:
            return
        self._notice = None
        self._notice_serial += 1  # an older timer must not clear a later Notice
        if notify:
            self._notify()

    def _expire_notice(self, serial: int) -> None:
        if serial != self._notice_serial or self._notice is None:
            return
        self._notice = None
        self._notify()

    def _archive_safely(self, action: Callable[[Archive], None]) -> None:
        """Run an Archive write; a failure is logged by type and never reaches the HUD."""
        if self._archive is None:
            return
        try:
            action(self._archive)
        except (sqlite3.Error, OSError) as error:
            self._record(f"archive-failed:{type(error).__name__}")

    def _record(self, event: str) -> None:
        """Report a content-free decision; never the text behind it."""
        if self._event_log is not None:
            self._event_log(event)

    def _notify(self) -> None:
        state = self.snapshot()
        for listener in tuple(self._listeners):
            listener(state)
