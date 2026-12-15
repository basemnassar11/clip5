"""Gtk.Application wiring for the Clip5 HUD."""

from __future__ import annotations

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

    def do_startup(self) -> None:  # noqa: N802 - GTK vfunc name
        Gtk.Application.do_startup(self)
        GLib.set_prgname("clip5")
        GLib.set_application_name(constants.APP_NAME)
        self._config = self._config_store.load()
        self._controller = self._build_controller()

    def _build_controller(self) -> ClipController:
        return ClipController(
            monitor=GtkClipboardMonitor(),
            clipboard=GtkClipboardWriter(),
            engine=HistoryEngine(clock=time.monotonic),
            gate=CaptureGate(),
            loop_guard=LoopGuard(clock=time.monotonic),
            schedule=_schedule,
        )

    def do_activate(self) -> None:  # noqa: N802 - GTK vfunc name
        if self._controller is None:
            return
        if self._window is None:
            self._window = HudWindow(
                application=self,
                on_copy_back=self._controller.copy_back,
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
