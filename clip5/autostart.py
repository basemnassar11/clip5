"""Opt-in XDG autostart entry for Clip5."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

APP_ID = "io.github.basemnassar11.Clip5"
AUTOSTART_FILENAME = f"{APP_ID}.desktop"


def default_path(environ: Mapping[str, str] | None = None) -> Path:
    """Return ``$XDG_CONFIG_HOME/autostart/<app-id>.desktop``."""
    env = os.environ if environ is None else environ
    config_home = env.get("XDG_CONFIG_HOME", "").strip()
    root = Path(config_home) if config_home else Path.home() / ".config"
    return root / "autostart" / AUTOSTART_FILENAME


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
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Clip5\n"
        "Comment=Floating clipboard history HUD\n"
        f"Exec={_exec_value(launcher)}\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n"
    )
    temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(content, encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    os.chmod(target, 0o600)
    return target


def uninstall(path: Path | str | None = None) -> bool:
    target = Path(path) if path is not None else default_path()
    try:
        target.unlink()
    except FileNotFoundError:
        return False
    return True
