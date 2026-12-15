"""Configuration store: schema mapping over the private documents module."""

from __future__ import annotations

import json
import re
import stat
from pathlib import Path

import pytest

from clip5.config import Config, ConfigStore, default_config_path

CORRUPT = re.compile(r"^config\.json\.corrupt-\d{8}T\d{6}(-\d+)?$")


def write(path: Path, document: object) -> ConfigStore:
    path.write_text(json.dumps(document), encoding="utf-8")
    return ConfigStore(path)


def corrupt_files(directory: Path) -> list[Path]:
    return [p for p in directory.iterdir() if CORRUPT.match(p.name)]


def test_saved_configuration_loads_back_equal_with_private_mode(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path / "clip5" / "config.json")
    config = Config(
        window_x=-12,
        window_y=340,
        sensitive_filter_enabled=False,
        filter_patterns=(r"token=\w+", "secret"),
    )

    store.save(config)

    assert store.load() == config
    assert stat.S_IMODE(store.path.stat().st_mode) == 0o600
    assert stat.S_IMODE(store.path.parent.stat().st_mode) == 0o700


def test_missing_file_loads_defaults(tmp_path: Path) -> None:
    assert ConfigStore(tmp_path / "config.json").load() == Config()


def test_missing_version_is_accepted(tmp_path: Path) -> None:
    store = write(tmp_path / "config.json", {"window_x": 5, "window_y": 6})

    assert store.load() == Config(window_x=5, window_y=6)
    assert corrupt_files(tmp_path) == []


@pytest.mark.parametrize("version", [2, 0, "1", True, None])
def test_wrong_version_is_set_aside(tmp_path: Path, version: object) -> None:
    store = write(tmp_path / "config.json", {"version": version, "window_x": 5, "window_y": 6})

    assert store.load() == Config()
    assert not store.path.exists()
    assert len(corrupt_files(tmp_path)) == 1


@pytest.mark.parametrize("content", [b"{not json", b"[1, 2]", b"\xff\xfe"])
def test_corrupt_file_is_set_aside_under_the_shared_name(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "config.json"
    path.write_bytes(content)

    assert ConfigStore(path).load() == Config()
    assert not path.exists()
    assert len(corrupt_files(tmp_path)) == 1


@pytest.mark.parametrize(
    ("x", "y"),
    [(40_000, 1), (1, -40_000), (1.5, 2), (1, "2"), (True, 2), (None, 2)],
)
def test_bad_coordinate_drops_the_position_only(tmp_path: Path, x: object, y: object) -> None:
    store = write(
        tmp_path / "config.json",
        {
            "window_x": x,
            "window_y": y,
            "sensitive_filter_enabled": False,
            "filter_patterns": ["abc"],
        },
    )

    assert store.load() == Config(
        sensitive_filter_enabled=False, filter_patterns=("abc",)
    )


def test_non_boolean_filter_switch_falls_back_to_default(tmp_path: Path) -> None:
    store = write(
        tmp_path / "config.json",
        {"sensitive_filter_enabled": "no", "window_x": 1, "window_y": 2},
    )

    assert store.load() == Config(window_x=1, window_y=2, sensitive_filter_enabled=True)


def test_non_text_patterns_fall_back_to_default(tmp_path: Path) -> None:
    store = write(tmp_path / "config.json", {"filter_patterns": "abc"})
    assert store.load().filter_patterns == ()

    store = write(tmp_path / "config.json", {"filter_patterns": ["a", 3, None, "b"]})
    assert store.load().filter_patterns == ("a", "b")


def test_default_path_follows_xdg_config_home(tmp_path: Path) -> None:
    assert default_config_path({"XDG_CONFIG_HOME": str(tmp_path)}) == (
        tmp_path / "clip5" / "config.json"
    )


@pytest.mark.parametrize("key", ["recents_capacity", "pin_limit"])
@pytest.mark.parametrize("value", [1, 12, 20])
def test_limits_load_and_round_trip(tmp_path: Path, key: str, value: int) -> None:
    store = write(tmp_path / "config.json", {key: value})
    config = store.load()
    assert getattr(config, key) == value

    store.save(config)
    assert store.load() == config


@pytest.mark.parametrize("key", ["recents_capacity", "pin_limit"])
@pytest.mark.parametrize("value", [None, True, 2.5, "3", 0, 21, -1])
def test_bad_limits_fall_back_to_five(tmp_path: Path, key: str, value: object) -> None:
    document = {} if value is None else {key: value}
    assert getattr(write(tmp_path / "config.json", document).load(), key) == 5


def test_archive_settings_load_and_round_trip(tmp_path: Path) -> None:
    store = write(tmp_path / "config.json", {"archive_enabled": True, "archive_max_records": 50})
    config = store.load()
    assert (config.archive_enabled, config.archive_max_records) == (True, 50)

    store.save(config)
    assert store.load() == config


@pytest.mark.parametrize(
    "document",
    [{}, {"archive_enabled": "yes", "archive_max_records": True}, {"archive_max_records": 0}, {"archive_max_records": 2.5}],
)
def test_archive_settings_fall_back_to_off_and_1000(tmp_path: Path, document: dict[str, object]) -> None:
    config = write(tmp_path / "config.json", document).load()
    assert (config.archive_enabled, config.archive_max_records) == (False, 1000)
