"""Install, remove and report the global shortcut and autostart entry.

System-installation state shared by the CLI and the tray, so both routes
build the same launcher command and give identical results.
"""

from __future__ import annotations

import shlex
from collections.abc import Callable
from pathlib import Path

from . import autostart, shortcuts
from .logging import ApplicationLog


def shortcut_command() -> str:
    return shlex.join([autostart.installed_launcher(), "--toggle"])


def install_shortcut() -> None:
    shortcuts.install(shortcut_command())


def install_autostart() -> Path:
    return autostart.install(autostart.installed_launcher())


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
    except (shortcuts.ShortcutError, OSError) as error:
        if log is not None:
            log.warning(f"{name}-toggle-failed", type(error).__name__)
    return installed()


def toggle_shortcut(log: ApplicationLog | None = None) -> bool:
    return _toggle(
        "shortcut", shortcuts.is_installed, install_shortcut, shortcuts.uninstall, log
    )


def toggle_autostart(log: ApplicationLog | None = None) -> bool:
    return _toggle(
        "autostart", autostart.is_installed, install_autostart, autostart.uninstall, log
    )
