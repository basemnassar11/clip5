"""Install and remove the opt-in GNOME Super+Shift+V custom keybinding."""

from __future__ import annotations

import ast
import os
import subprocess
from collections.abc import Mapping, Sequence

BINDING = "<Super><Shift>v"
DISPLAY_BINDING = "Super+Shift+V"
CUSTOM_PATH = (
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/clip5/"
)
CUSTOM_SCHEMA = (
    "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:" + CUSTOM_PATH
)
MEDIA_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
CONFLICT_SCHEMAS = (
    "org.gnome.desktop.wm.keybindings",
    "org.gnome.shell.keybindings",
    "org.gnome.settings-daemon.plugins.media-keys",
)


class ShortcutError(RuntimeError):
    """The shortcut could not be inspected, installed, or removed."""


def _environment(environ: Mapping[str, str] | None) -> dict[str, str]:
    return dict(os.environ if environ is None else environ)


def _run(
    arguments: Sequence[str],
    environ: Mapping[str, str] | None,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            list(arguments),
            capture_output=True,
            text=True,
            timeout=8,
            env=_environment(environ),
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ShortcutError(f"gsettings could not be run: {type(error).__name__}") from error


def _get(schema: str, key: str, environ: Mapping[str, str] | None) -> str:
    result = _run(["gsettings", "get", schema, key], environ)
    if result.returncode != 0:
        raise ShortcutError(f"could not read {schema} {key}")
    return result.stdout.strip()


def _set(
    schema: str,
    key: str,
    value: str,
    environ: Mapping[str, str] | None,
) -> None:
    result = _run(["gsettings", "set", schema, key, value], environ)
    if result.returncode != 0:
        raise ShortcutError(f"could not write {schema} {key}")


def _reset(schema: str, key: str, environ: Mapping[str, str] | None) -> None:
    _run(["gsettings", "reset", schema, key], environ)


def _quote(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _parse(value: str) -> object:
    stripped = value.strip()
    if stripped.startswith("@as "):
        stripped = stripped[4:].strip()
    try:
        return ast.literal_eval(stripped)
    except (ValueError, SyntaxError):
        return None


def _paths(environ: Mapping[str, str] | None) -> list[str]:
    parsed = _parse(_get(MEDIA_SCHEMA, "custom-keybindings", environ))
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, str)]


def _write_paths(paths: Sequence[str], environ: Mapping[str, str] | None) -> None:
    literal = "[" + ", ".join(_quote(path) for path in paths) + "]"
    _set(MEDIA_SCHEMA, "custom-keybindings", literal, environ)


def is_installed(environ: Mapping[str, str] | None = None) -> bool:
    """Return whether the Clip5 custom binding is present and active."""
    try:
        if CUSTOM_PATH not in _paths(environ):
            return False
        value = _parse(_get(CUSTOM_SCHEMA, "binding", environ))
        return value == BINDING
    except ShortcutError:
        return False


def installed_command(environ: Mapping[str, str] | None = None) -> str:
    try:
        value = _parse(_get(CUSTOM_SCHEMA, "command", environ))
    except ShortcutError:
        return ""
    return value if isinstance(value, str) else ""


def find_conflict(environ: Mapping[str, str] | None = None) -> str | None:
    """Return a human-readable conflict with the target binding, if any."""
    try:
        paths = _paths(environ)
    except ShortcutError:
        return "the keybinding settings are unavailable"

    for path in paths:
        if path == CUSTOM_PATH:
            continue
        try:
            value = _parse(
                _get(
                    "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"
                    + path,
                    "binding",
                    environ,
                )
            )
        except ShortcutError:
            continue
        if value == BINDING:
            return f"another custom keybinding ({path})"

    for schema in CONFLICT_SCHEMAS:
        result = _run(["gsettings", "list-recursively", schema], environ)
        if result.returncode != 0:
            continue
        for line in result.stdout.splitlines():
            parts = line.split(None, 2)
            if len(parts) == 3 and BINDING in parts[2]:
                return f"{parts[0]} {parts[1]}"
    return None


def install(command: str, environ: Mapping[str, str] | None = None) -> None:
    """Install the custom keybinding, refusing to overwrite a conflict."""
    conflict = find_conflict(environ)
    if conflict is not None:
        raise ShortcutError(
            f"{DISPLAY_BINDING} is already used by {conflict}; nothing was changed"
        )

    paths = _paths(environ)
    if CUSTOM_PATH not in paths:
        paths.append(CUSTOM_PATH)
        _write_paths(paths, environ)

    _set(CUSTOM_SCHEMA, "name", _quote("Clip5"), environ)
    _set(CUSTOM_SCHEMA, "command", _quote(command), environ)
    _set(CUSTOM_SCHEMA, "binding", _quote(BINDING), environ)


def uninstall(environ: Mapping[str, str] | None = None) -> bool:
    """Remove the Clip5 binding and leave unrelated keybindings untouched."""
    try:
        paths = _paths(environ)
    except ShortcutError:
        return False

    changed = False
    if CUSTOM_PATH in paths:
        _write_paths([path for path in paths if path != CUSTOM_PATH], environ)
        changed = True

    for key in ("name", "command", "binding"):
        _reset(CUSTOM_SCHEMA, key, environ)
    return changed
