"""Install, remove and report the global shortcut and autostart entry.

System-installation state shared by the CLI and the tray, so both routes
build the same launcher command and give identical results.
"""

from __future__ import annotations

import shlex

from . import autostart, shortcuts
from .logging import ApplicationLog


def shortcut_command() -> str:
    return shlex.join([autostart.installed_launcher(), "--toggle"])


def shortcut_installed() -> bool:
    return shortcuts.is_installed()


def install_shortcut() -> None:
    shortcuts.install(shortcut_command())


def remove_shortcut() -> None:
    shortcuts.uninstall()


def autostart_installed() -> bool:
    return autostart.is_installed()


def install_autostart():
    return autostart.install(autostart.installed_launcher())


def remove_autostart() -> None:
    autostart.uninstall()


def _toggle(
    name: str,
    installed,
    install,
    remove,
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
        "shortcut", shortcut_installed, install_shortcut, remove_shortcut, log
    )


def toggle_autostart(log: ApplicationLog | None = None) -> bool:
    return _toggle(
        "autostart", autostart_installed, install_autostart, remove_autostart, log
    )
