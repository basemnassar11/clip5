"""Gtk.Application wiring: single instance, commands, and the Clip5 lifetime.

One process owns the session bus. A second ``clip5`` invocation registers
remotely, forwards its command line to the primary instance, and exits, so the
HUD is never duplicated. Commands only change controller state; the HUD window
follows it and is never recreated. Signals and Quit stop the monitor, flush
history, destroy the HUD, and leave no process behind.
"""

from __future__ import annotations

import signal
import shlex
import sys
import time
from collections.abc import Callable

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gio, GLib, Gtk

from . import __version__, autostart, constants, shortcuts
from .capture import CaptureGate, LoopGuard
from .cli import Command, CommandLineError, parse_command
from .config import Config, ConfigStore
from .controller import ClipController
from .engine import HistoryEngine
from .gtk_clipboard import GtkClipboardMonitor, GtkClipboardWriter
from .logging import ApplicationLog, create_log
from .sensitive import SensitiveFilter
from .storage import HistoryStore
from .tray import Clip5Tray
from .window import HudWindow


def _schedule(delay_seconds: float, callback: Callable[[], None]) -> int:
    def run() -> bool:
        callback()
        return GLib.SOURCE_REMOVE

    return GLib.timeout_add(max(1, round(delay_seconds * 1000)), run)


def _signal_name(signum: int) -> str:
    try:
        return signal.Signals(signum).name
    except ValueError:
        return f"signal-{signum}"


class Clip5Application(Gtk.Application):
    """Owns the session-bus instance, the HUD window, and the clipboard monitor."""

    def __init__(self) -> None:
        super().__init__(
            application_id=constants.APP_ID,
            flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
        )
        self._window: HudWindow | None = None
        self._controller: ClipController | None = None
        self._tray: Clip5Tray | None = None
        self._config_store = ConfigStore()
        self._config = Config()
        self._sensitive_filter = SensitiveFilter()
        self._signal_sources: dict[int, int] = {}
        self._log: ApplicationLog = create_log()
        self._holding = False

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
        self.hold()
        self._holding = True
        self._log.info("startup", f"version={__version__}")

    def _build_controller(self) -> ClipController:
        return ClipController(
            monitor=GtkClipboardMonitor(),
            clipboard=GtkClipboardWriter(),
            engine=HistoryEngine(clock=time.time),
            gate=CaptureGate(),
            loop_guard=LoopGuard(clock=time.monotonic),
            filter=self._sensitive_filter,
            schedule=_schedule,
            store=HistoryStore(),
            event_log=self._log_decision,
        )

    def _log_decision(self, event: str) -> None:
        self._log.info("decision", event)

    def _warn_about_invalid_filter_patterns(self) -> None:
        count = self._sensitive_filter.invalid_pattern_count
        if count == 0:
            return
        noun = "pattern" if count == 1 else "patterns"
        self._log.warning("filter-patterns-skipped", str(count))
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
        self._log.info("signal", _signal_name(signum))
        self.quit()
        return GLib.SOURCE_REMOVE

    def do_command_line(self, command_line: Gio.ApplicationCommandLine) -> int:  # noqa: N802
        try:
            command = parse_command(_command_arguments(command_line.get_arguments()))
        except CommandLineError as error:
            self._log.error("command-invalid", f"status={error.status}")
            return error.status or 2
        except Exception as error:  # noqa: BLE001 - never traceback out of a vfunc
            self._log.error("command-failed", type(error).__name__)
            return 1

        self._log.info("command", command.value)
        if command is Command.QUIT:
            self._request_quit()
            return 0

        try:
            self._dispatch(command)
        except Exception as error:  # noqa: BLE001 - the HUD must survive a bad command
            self._log.error("command-failed", type(error).__name__)
            return 1
        return 0

    def _dispatch(self, command: Command) -> None:
        controller = self._controller
        if controller is None:
            return
        self._ensure_running()
        if command is Command.SHOW:
            controller.show()
        elif command is Command.HIDE:
            controller.hide()
        elif command is Command.TOGGLE:
            controller.toggle_visible()
        elif command is Command.PAUSE:
            controller.pause()
        elif command is Command.RESUME:
            controller.resume()
        elif command is Command.CLEAR:
            controller.clear_all()

    def do_activate(self) -> None:  # noqa: N802 - GTK vfunc name
        if self._controller is None:
            return
        self._ensure_running()
        self._controller.show()

    def _ensure_running(self) -> HudWindow:
        """Create the HUD once and start Capture without mapping the window."""
        if self._controller is None:
            raise RuntimeError("the controller was not started")
        if self._window is None:
            self._window = HudWindow(
                application=self,
                on_copy_back=self._controller.copy_back,
                on_toggle_pause=self._controller.toggle_pause,
                on_pin=self._controller.pin,
                on_unpin=self._controller.unpin,
                on_delete=self._controller.delete,
                on_clear_all=self._controller.clear_all,
                on_hide=self._controller.hide,
                initial_position=self._config.position,
                on_position_changed=self._remember_position,
            )
            self._controller.subscribe(self._window.render)
            self._window.render(self._controller.snapshot())
        self._controller.start()
        if self._tray is None:
            self._tray = Clip5Tray(
                on_show=self._controller.show,
                on_hide=self._controller.hide,
                on_pause=self._controller.pause,
                on_resume=self._controller.resume,
                on_clear=self._controller.clear_all,
                on_quit=self.quit,
                on_toggle_shortcut=self._toggle_shortcut,
                on_toggle_autostart=self._toggle_autostart,
                log=self._log,
            )
            self._controller.subscribe(self._tray.render)
            self._tray.render(self._controller.snapshot())
            self._tray.set_shortcut_installed(shortcuts.is_installed())
            self._tray.set_autostart_installed(autostart.is_installed())
        return self._window

    def _request_quit(self) -> None:
        GLib.idle_add(self._quit_from_command)

    def _quit_from_command(self) -> bool:
        self.quit()
        return GLib.SOURCE_REMOVE

    def do_shutdown(self) -> None:  # noqa: N802 - GTK vfunc name
        if self._window is not None:
            self._window.flush_position()
            self._window.destroy()
            self._window = None
        self._remove_signal_handlers()
        if self._tray is not None:
            self._tray.stop()
            self._tray = None
        if self._controller is not None:
            self._controller.stop()
        self._log.info("shutdown")
        if self._holding:
            self._holding = False
            self.release()
        Gtk.Application.do_shutdown(self)

    def _remember_position(self, x: int, y: int) -> None:
        if (x, y) == self._config.position:
            return
        self._config = self._config.with_position(x, y)
        try:
            self._config_store.save(self._config)
        except OSError as error:
            self._log.error("config-save-failed", type(error).__name__)
            print(f"clip5: could not save the window position: {error}", file=sys.stderr)

    def _launcher(self) -> str:
        return autostart.installed_launcher()

    def _toggle_shortcut(self) -> bool:
        try:
            if shortcuts.is_installed():
                shortcuts.uninstall()
                installed = False
            else:
                shortcuts.install(shlex.join([self._launcher(), "--toggle"]))
                installed = True
        except (shortcuts.ShortcutError, OSError) as error:
            self._log.warning("shortcut-toggle-failed", type(error).__name__)
            installed = shortcuts.is_installed()
        if self._tray is not None:
            self._tray.set_shortcut_installed(installed)
        return installed

    def _toggle_autostart(self) -> bool:
        try:
            if autostart.is_installed():
                autostart.uninstall()
                installed = False
            else:
                autostart.install(self._launcher())
                installed = True
        except OSError as error:
            self._log.warning("autostart-toggle-failed", type(error).__name__)
            installed = autostart.is_installed()
        if self._tray is not None:
            self._tray.set_autostart_installed(installed)
        return installed


def _command_arguments(arguments: list[str]) -> list[str]:
    """Drop the program name that ``GApplicationCommandLine`` may include."""
    if arguments and not arguments[0].startswith("-"):
        return arguments[1:]
    return list(arguments)
