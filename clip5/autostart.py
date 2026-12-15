"""Opt-in XDG autostart entry for Clip5."""

from __future__ import annotations

from pathlib import Path

from . import constants, private_files

AUTOSTART_FILENAME = f"{constants.APP_ID}.desktop"


def default_path() -> Path:
    """Return ``$XDG_CONFIG_HOME/autostart/<app-id>.desktop``."""
    return private_files.xdg_config_home() / "autostart" / AUTOSTART_FILENAME


def installed_launcher() -> str:
    """Use the installed launcher, falling back to the per-user install path."""
    from shutil import which

    found = which("clip5")
    if found:
        return found
    return str(Path.home() / ".local" / "bin" / "clip5")


def _exec_value(launcher: str) -> str:
    if any(character in launcher for character in ' \t"\'\\'):
        escaped = launcher.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return launcher


def is_installed(path: Path | str | None = None) -> bool:
    target = Path(path) if path is not None else default_path()
    return target.is_file()


def install(launcher: str, path: Path | str | None = None) -> Path:
    """Write an autostart entry that launches Clip5 visibly at login."""
    target = Path(path) if path is not None else default_path()
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Clip5\n"
        "Comment=Floating clipboard history HUD\n"
        f"Exec={_exec_value(launcher)}\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n"
    )
    # The autostart directory belongs to the desktop, so its mode is left alone.
    private_files.write_private_file(target, content, own_directory=False)
    return target


def uninstall(path: Path | str | None = None) -> bool:
    target = Path(path) if path is not None else default_path()
    try:
        target.unlink()
    except FileNotFoundError:
        return False
    return True
