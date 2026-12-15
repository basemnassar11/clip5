"""Versioned, private user configuration for Clip5.

The configuration is a small JSON document owned by the user. Missing files
fall back to defaults, malformed files are set aside instead of being silently
overwritten, and every save is atomic with private permissions.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

CONFIG_VERSION = 1
CONFIG_DIR_NAME = "clip5"
CONFIG_FILE_NAME = "config.json"
CONFIG_DIR_MODE = 0o700
CONFIG_FILE_MODE = 0o600
MAX_WINDOW_COORDINATE = 32_767


@dataclass(frozen=True, slots=True)
class Config:
    """User-owned settings that survive restarts."""

    window_x: int | None = None
    window_y: int | None = None
    sensitive_filter_enabled: bool = True
    filter_patterns: tuple[str, ...] = ()

    @property
    def position(self) -> tuple[int, int] | None:
        if self.window_x is None or self.window_y is None:
            return None
        return (self.window_x, self.window_y)

    def with_position(self, x: int, y: int) -> Config:
        return replace(self, window_x=int(x), window_y=int(y))


def default_config_path(environ: Mapping[str, str] | None = None) -> Path:
    """Return ``$XDG_CONFIG_HOME/clip5/config.json`` with a home fallback."""
    source = os.environ if environ is None else environ
    configured = source.get("XDG_CONFIG_HOME", "").strip()
    root = Path(configured) if configured else Path.home() / ".config"
    return root / CONFIG_DIR_NAME / CONFIG_FILE_NAME


def _valid_coordinate(value: object) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and -MAX_WINDOW_COORDINATE <= value <= MAX_WINDOW_COORDINATE
    )


def _config_from_mapping(data: Mapping[str, Any]) -> Config:
    defaults = Config()
    x = data.get("window_x")
    y = data.get("window_y")
    has_position = _valid_coordinate(x) and _valid_coordinate(y)

    enabled = data.get("sensitive_filter_enabled")
    if not isinstance(enabled, bool):
        enabled = defaults.sensitive_filter_enabled

    raw_patterns = data.get("filter_patterns")
    if isinstance(raw_patterns, list):
        patterns = tuple(pattern for pattern in raw_patterns if isinstance(pattern, str))
    elif isinstance(raw_patterns, tuple):
        patterns = tuple(pattern for pattern in raw_patterns if isinstance(pattern, str))
    else:
        patterns = defaults.filter_patterns

    return Config(
        window_x=x if has_position else None,
        window_y=y if has_position else None,
        sensitive_filter_enabled=enabled,
        filter_patterns=patterns,
    )


class ConfigStore:
    """Loads and atomically saves the user's Clip5 configuration."""

    def __init__(self, path: Path | str | None = None) -> None:
        self._path = Path(path) if path is not None else default_config_path()

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> Config:
        """Read the configuration, quarantining a corrupt file."""
        try:
            raw = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return Config()
        except UnicodeDecodeError:
            self._quarantine()
            return Config()
        except OSError:
            return Config()

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            self._quarantine()
            return Config()
        if not isinstance(data, dict):
            self._quarantine()
            return Config()
        version = data.get("version", CONFIG_VERSION)
        if version != CONFIG_VERSION:
            self._quarantine()
            return Config()
        return _config_from_mapping(data)

    def save(self, config: Config) -> None:
        """Write the configuration atomically with mode 0600."""
        payload = {
            "version": CONFIG_VERSION,
            "window_x": config.window_x,
            "window_y": config.window_y,
            "sensitive_filter_enabled": config.sensitive_filter_enabled,
            "filter_patterns": list(config.filter_patterns),
        }
        data = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8") + b"\n"

        directory = self._path.parent
        directory.mkdir(mode=CONFIG_DIR_MODE, parents=True, exist_ok=True)
        with suppress(OSError):
            os.chmod(directory, CONFIG_DIR_MODE)

        temporary = directory / f".{self._path.name}.{os.getpid()}.{time.time_ns()}.tmp"
        descriptor = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            CONFIG_FILE_MODE,
        )
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self._path)
        finally:
            with suppress(FileNotFoundError):
                temporary.unlink()
        with suppress(OSError):
            os.chmod(self._path, CONFIG_FILE_MODE)

    def _quarantine(self) -> None:
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime())
        target = self._path.with_name(f"{self._path.name}.corrupt-{stamp}")
        counter = 1
        while target.exists():
            target = self._path.with_name(f"{self._path.name}.corrupt-{stamp}-{counter}")
            counter += 1
        with suppress(OSError):
            os.replace(self._path, target)
