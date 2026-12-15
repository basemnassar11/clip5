"""Install and remove the opt-in GNOME Super+Shift+V custom keybinding."""

from __future__ import annotations

import ast
import re
import subprocess
from collections.abc import Sequence
from typing import Protocol

BINDING = "<Super><Shift>v"
DISPLAY_BINDING = "Super+Shift+V"
CUSTOM_PATH = (
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/clip5/"
)
MEDIA_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM_SCHEMA_PREFIX = MEDIA_SCHEMA + ".custom-keybinding:"
CUSTOM_SCHEMA = CUSTOM_SCHEMA_PREFIX + CUSTOM_PATH
CONFLICT_SCHEMAS = (
    "org.gnome.desktop.wm.keybindings",
    "org.gnome.shell.keybindings",
    MEDIA_SCHEMA,
)

MODIFIER_ALIASES = {
    "primary": "control",
    "ctrl": "control",
    "control": "control",
    "mod1": "alt",
    "alt": "alt",
    "mod4": "super",
    "super": "super",
    "shift": "shift",
}
ACCELERATOR_TOKEN = re.compile(r"<([^<>]+)>|([^<>]+)")


def _normalize_accelerator(value: str) -> tuple[tuple[str, ...], str] | None:
    modifiers: list[str] = []
    key = ""
    for match in ACCELERATOR_TOKEN.finditer(value):
        modifier, character = match.groups()
        if modifier is not None:
            name = modifier.strip().lower()
            modifiers.append(MODIFIER_ALIASES.get(name, name))
        elif character is not None and character.strip():
            key = character.strip().lower()
    if not key:
        return None
    return (tuple(sorted(set(modifiers))), key)


def _binding_values(value: str) -> tuple[str, ...]:
    parsed = _parse(value)
    if isinstance(parsed, str):
        return (parsed,)
    if isinstance(parsed, list):
        return tuple(item for item in parsed if isinstance(item, str))
    matches = re.findall(r"'([^']*)'|\"([^\"]*)\"", value)
    quoted = tuple(first or second for first, second in matches if first or second)
    if quoted:
        return quoted
    stripped = value.strip()
    return (stripped,) if stripped else ()


TARGET = _normalize_accelerator(BINDING)


def _matches_target(value: str) -> bool:
    return any(
        _normalize_accelerator(binding) == TARGET
        for binding in _binding_values(value)
    )


class ShortcutError(RuntimeError):
    """The shortcut could not be inspected, installed, or removed."""


class GSettings(Protocol):
    """The four ``gsettings`` commands Clip5 uses, on GVariant text."""

    def get(self, schema: str, key: str) -> str: ...

    def set(self, schema: str, key: str, value: str) -> None: ...

    def reset(self, schema: str, key: str) -> None: ...

    def list_recursively(self, schema: str) -> str: ...


class SubprocessGSettings:
    """Runs the real ``gsettings`` command."""

    def _run(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        try:
            return subprocess.run(
                ["gsettings", *arguments],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ShortcutError(
                f"gsettings could not be run: {type(error).__name__}"
            ) from error

    def get(self, schema: str, key: str) -> str:
        result = self._run("get", schema, key)
        if result.returncode != 0:
            raise ShortcutError(f"could not read {schema} {key}")
        return result.stdout.strip()

    def set(self, schema: str, key: str, value: str) -> None:
        if self._run("set", schema, key, value).returncode != 0:
            raise ShortcutError(f"could not write {schema} {key}")

    def reset(self, schema: str, key: str) -> None:
        self._run("reset", schema, key)  # best-effort: a failed reset is ignored

    def list_recursively(self, schema: str) -> str:
        result = self._run("list-recursively", schema)
        if result.returncode != 0:
            raise ShortcutError(f"could not list {schema}")
        return result.stdout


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


def _paths(gsettings: GSettings) -> list[str]:
    parsed = _parse(gsettings.get(MEDIA_SCHEMA, "custom-keybindings"))
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, str)]


def _write_paths(gsettings: GSettings, paths: Sequence[str]) -> None:
    literal = "[" + ", ".join(_quote(path) for path in paths) + "]"
    gsettings.set(MEDIA_SCHEMA, "custom-keybindings", literal)


def is_installed(gsettings: GSettings) -> bool:
    """Return whether the Clip5 custom binding is present and active."""
    try:
        if CUSTOM_PATH not in _paths(gsettings):
            return False
        return _matches_target(gsettings.get(CUSTOM_SCHEMA, "binding"))
    except ShortcutError:
        return False


def find_conflict(gsettings: GSettings) -> str | None:
    """Return a human-readable conflict with the target binding, if any."""
    try:
        paths = _paths(gsettings)
    except ShortcutError:
        return "the keybinding settings are unavailable"

    for path in paths:
        if path == CUSTOM_PATH:
            continue
        try:
            value = gsettings.get(CUSTOM_SCHEMA_PREFIX + path, "binding")
        except ShortcutError:
            continue
        if _matches_target(value):
            return f"another custom keybinding ({path})"

    for schema in CONFLICT_SCHEMAS:
        try:
            listing = gsettings.list_recursively(schema)
        except ShortcutError:
            continue
        for line in listing.splitlines():
            parts = line.split(None, 2)
            if len(parts) == 3 and _matches_target(parts[2]):
                return f"{parts[0]} {parts[1]}"
    return None


def install(gsettings: GSettings, command: str) -> None:
    """Install the custom keybinding, refusing to overwrite a conflict."""
    conflict = find_conflict(gsettings)
    if conflict is not None:
        raise ShortcutError(
            f"{DISPLAY_BINDING} is already used by {conflict}; nothing was changed"
        )

    paths = _paths(gsettings)
    if CUSTOM_PATH not in paths:
        paths.append(CUSTOM_PATH)
        _write_paths(gsettings, paths)

    gsettings.set(CUSTOM_SCHEMA, "name", _quote("Clip5"))
    gsettings.set(CUSTOM_SCHEMA, "command", _quote(command))
    gsettings.set(CUSTOM_SCHEMA, "binding", _quote(BINDING))


def uninstall(gsettings: GSettings) -> bool:
    """Remove the Clip5 binding and leave unrelated keybindings untouched."""
    try:
        paths = _paths(gsettings)
    except ShortcutError:
        return False

    changed = False
    if CUSTOM_PATH in paths:
        _write_paths(gsettings, [path for path in paths if path != CUSTOM_PATH])
        changed = True

    for key in ("name", "command", "binding"):
        gsettings.reset(CUSTOM_SCHEMA, key)
    return changed
