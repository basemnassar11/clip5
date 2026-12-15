"""Versioned, private user configuration for Clip5.

The configuration is a small JSON document owned by the user. This module owns
only the schema mapping; file safety (paths, set-aside, atomic private writes)
lives in ``private_files``. A missing version is accepted on purpose so
hand-written files work; a wrong version is set aside.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from . import constants, private_files

CONFIG_VERSION = 1
CONFIG_DIR_NAME = "clip5"
CONFIG_FILE_NAME = "config.json"
MAX_WINDOW_COORDINATE = 32_767
DEFAULT_LIMIT = constants.RECENTS_CAPACITY  # also the default Pin Limit
MAX_LIMIT = 20
DEFAULT_ARCHIVE_MAX_RECORDS = 1000


@dataclass(frozen=True, slots=True)
class Config:
    """User-owned settings that survive restarts."""

    window_x: int | None = None
    window_y: int | None = None
    sensitive_filter_enabled: bool = True
    filter_patterns: tuple[str, ...] = ()
    recents_capacity: int = DEFAULT_LIMIT
    pin_limit: int = DEFAULT_LIMIT
    archive_enabled: bool = False
    archive_max_records: int = DEFAULT_ARCHIVE_MAX_RECORDS

    @property
    def position(self) -> tuple[int, int] | None:
        if self.window_x is None or self.window_y is None:
            return None
        return (self.window_x, self.window_y)

    def with_position(self, x: int, y: int) -> Config:
        return replace(self, window_x=int(x), window_y=int(y))


def default_config_path(environ: Mapping[str, str] | None = None) -> Path:
    """Return ``$XDG_CONFIG_HOME/clip5/config.json`` with a home fallback."""
    return private_files.xdg_config_home(environ) / CONFIG_DIR_NAME / CONFIG_FILE_NAME


def _valid_coordinate(value: object) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and -MAX_WINDOW_COORDINATE <= value <= MAX_WINDOW_COORDINATE
    )


def _limit(value: object) -> int:
    """A Recents Capacity or Pin Limit: an integer 1-20, else the default five."""
    value = _positive(value, DEFAULT_LIMIT)
    return value if value <= MAX_LIMIT else DEFAULT_LIMIT


def _positive(value: object, default: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else default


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
        recents_capacity=_limit(data.get("recents_capacity")),
        pin_limit=_limit(data.get("pin_limit")),
        archive_enabled=data.get("archive_enabled") is True,
        archive_max_records=_positive(data.get("archive_max_records"), DEFAULT_ARCHIVE_MAX_RECORDS),
    )


class ConfigStore:
    """Loads and atomically saves the user's Clip5 configuration."""

    def __init__(self, path: Path | str | None = None) -> None:
        self._path = Path(path) if path is not None else default_config_path()

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> Config:
        """Read the configuration, setting a corrupt or wrong-version file aside."""
        document = private_files.read_json_object(self._path)
        if document is None:
            return Config()
        version = document.get("version", CONFIG_VERSION)
        if isinstance(version, bool) or version != CONFIG_VERSION:
            private_files.set_aside(self._path)
            return Config()
        return _config_from_mapping(document)

    def save(self, config: Config) -> None:
        """Write the configuration atomically with mode 0600."""
        payload = {
            "version": CONFIG_VERSION,
            "window_x": config.window_x,
            "window_y": config.window_y,
            "sensitive_filter_enabled": config.sensitive_filter_enabled,
            "filter_patterns": list(config.filter_patterns),
            "recents_capacity": config.recents_capacity,
            "pin_limit": config.pin_limit,
            "archive_enabled": config.archive_enabled,
            "archive_max_records": config.archive_max_records,
        }
        private_files.write_private_file(
            self._path, json.dumps(payload, indent=2, sort_keys=True) + "\n"
        )
