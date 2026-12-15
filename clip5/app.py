"""Gtk.Application wiring for the Clip5 HUD."""

from __future__ import annotations

import signal
import sys
import time
from collections.abc import Callable

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gio, GLib, Gtk

from . import constants
from .capture import CaptureGate, LoopGuard
from .config import Config, ConfigStore
from .controller import ClipController
from .engine import HistoryEngine
from .gtk_clipboard import GtkClipboardMonitor, GtkClipboardWriter
from .sensitive import SensitiveFilter
from .storage import HistoryStore
from .window import HudWindow


def _schedule(delay_seconds: float, callback: Callable[[], None]) -> int:
    def run() -> bool:
        callback()
        return GLib.SOURCE_REMOVE

    return GLib.timeout_add(max(1, round(delay_seconds * 1000)), run)


class Clip5Application(Gtk.Application):
    """Owns the HUD window, the clipboard monitor, and the GTK main loop."""

    def __init__(self) -> None:
        super().__init__(
            application_id=constants.APP_ID,
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self._window: HudWindow | None = None
        self._controller: ClipController | None = None
        self._config_store = ConfigStore()
        self._config = Config()
        self._sensitive_filter = SensitiveFilter()
        self._signal_sources: dict[int, int] = {}

    def do_startup(self) -> None:  # noqa: N802 - GTK vfunc name
        Gtk.Application.do_startup(self)
        GLib.set_prgname("clip5")
        GLib.set_application_name(constants.APP_NAME)
        self._config = self._config_store.load()
        self._sensitive_filter = SensitiveFilter(
            enabled=self._config.sensitive_filter_enabled,
            patterns=self._config.filter_patterns,
        )
        self._warn_about_invalid_filter_patterns()
        self._controller = self._build_controller()
        self._install_signal_handlers()

    def _build_controller(self) -> ClipController:
        return ClipController(
            monitor=GtkClipboardMonitor(),
            clipboard=GtkClipboardWriter(),
            engine=HistoryEngine(clock=time.monotonic),
            gate=CaptureGate(),
            loop_guard=LoopGuard(clock=time.monotonic),
            filter=self._sensitive_filter,
            schedule=_schedule,
            store=HistoryStore(),
        )

    def _warn_about_invalid_filter_patterns(self) -> None:
        count = self._sensitive_filter.invalid_pattern_count
        if count == 0:
            return
        noun = "pattern" if count == 1 else "patterns"
        print(
            f"clip5: skipped {count} invalid sensitive filter {noun} from the configuration",
            file=sys.stderr,
        )

    def _install_signal_handlers(self) -> None:
        for signum in (signal.SIGINT, signal.SIGTERM):
            source = GLib.unix_signal_add(
                GLib.PRIORITY_DEFAULT,
                signum,
                self._on_termination_signal,
                signum,
            )
            if source:
                self._signal_sources[signum] = source

    def _remove_signal_handlers(self) -> None:
        sources = list(self._signal_sources.values())
        self._signal_sources.clear()
        for source in sources:
            GLib.source_remove(source)

    def _on_termination_signal(self, signum: int) -> bool:
        self._signal_sources.pop(signum, None)
        self._remove_signal_handlers()
        self.quit()
        return GLib.SOURCE_REMOVE

    def do_activate(self) -> None:  # noqa: N802 - GTK vfunc name
        if self._controller is None:
            return
        if self._window is None:
            self._window = HudWindow(
                application=self,
                on_copy_back=self._controller.copy_back,
                on_toggle_pause=self._controller.toggle_pause,
                on_pin=self._controller.pin,
                on_unpin=self._controller.unpin,
                on_delete=self._controller.delete,
                on_clear_all=self._controller.clear_all,
                initial_position=self._config.position,
                on_position_changed=self._remember_position,
            )
            self._controller.subscribe(self._window.render)
            self._window.render(self._controller.snapshot())
        self._window.show_hud()
        self._controller.start()

    def do_shutdown(self) -> None:  # noqa: N802 - GTK vfunc name
        if self._window is not None:
            self._window.flush_position()
        self._remove_signal_handlers()
        if self._controller is not None:
            self._controller.stop()
        Gtk.Application.do_shutdown(self)

    def _remember_position(self, x: int, y: int) -> None:
        if (x, y) == self._config.position:
            return
        self._config = self._config.with_position(x, y)
        try:
            self._config_store.save(self._config)
        except OSError as error:
            print(f"clip5: could not save the window position: {error}", file=sys.stderr)
