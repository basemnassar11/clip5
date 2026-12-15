"""Install, remove and report the global shortcut and autostart entry.

One object owns both installations, so the CLI and the tray build the same
launcher command and see the same results.
"""

from __future__ import annotations

import shlex
from collections.abc import Callable
from pathlib import Path

from . import autostart, shortcuts
from .logging import ApplicationLog
from .shortcuts import DISPLAY_BINDING, GSettings, ShortcutError, SubprocessGSettings


class Integrations:
    def __init__(
        self,
        gsettings: GSettings,
        autostart_path: Path,
        launcher: str,
        log: ApplicationLog | None = None,
    ) -> None:
        self._gsettings = gsettings
        self._autostart_path = autostart_path
        self._launcher = launcher
        self._log = log

    @property
    def shortcut_binding(self) -> str:
        return DISPLAY_BINDING

    @property
    def shortcut_command(self) -> str:
        return shlex.join([self._launcher, "--toggle"])

    def shortcut_installed(self) -> bool:
        return shortcuts.is_installed(self._gsettings)

    def install_shortcut(self) -> None:
        shortcuts.install(self._gsettings, self.shortcut_command)

    def uninstall_shortcut(self) -> bool:
        return shortcuts.uninstall(self._gsettings)

    def autostart_installed(self) -> bool:
        return autostart.is_installed(self._autostart_path)

    def install_autostart(self) -> Path:
        return autostart.install(self._launcher, self._autostart_path)

    def uninstall_autostart(self) -> bool:
        return autostart.uninstall(self._autostart_path)

    def toggle_shortcut(self) -> bool:
        return _toggle(
            "shortcut",
            self.shortcut_installed,
            self.install_shortcut,
            self.uninstall_shortcut,
            self._log,
        )

    def toggle_autostart(self) -> bool:
        return _toggle(
            "autostart",
            self.autostart_installed,
            self.install_autostart,
            self.uninstall_autostart,
            self._log,
        )


def for_system(log: ApplicationLog | None = None) -> Integrations:
    """Integrations bound to the real ``gsettings``, autostart path and launcher."""
    return Integrations(
        SubprocessGSettings(), autostart.default_path(), autostart.installed_launcher(), log
    )


def _toggle(
    name: str,
    installed: Callable[[], bool],
    install: Callable[[], object],
    remove: Callable[[], object],
    log: ApplicationLog | None,
) -> bool:
    """Flip the state and return what is actually installed afterwards."""
    try:
        remove() if installed() else install()
    except (ShortcutError, OSError) as error:
        if log is not None:
            log.warning(f"{name}-toggle-failed", type(error).__name__)
    return installed()
