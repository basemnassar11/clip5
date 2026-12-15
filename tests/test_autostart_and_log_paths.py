"""Autostart entry and log: private-document behaviour seen through their interfaces."""

from __future__ import annotations

import stat
from pathlib import Path

import pytest

from clip5 import autostart
from clip5.logging import create_log


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    return tmp_path


def test_install_writes_entry_0600_and_leaves_existing_directory_mode(home: Path) -> None:
    directory = home / ".config" / "autostart"
    directory.mkdir(parents=True)
    directory.chmod(0o755)
    entry = autostart.install("/usr/bin/clip5")
    assert entry == directory / autostart.AUTOSTART_FILENAME
    assert _mode(entry) == 0o600
    assert _mode(directory) == 0o755
    assert "Exec=/usr/bin/clip5\n" in entry.read_text()
    assert [p.name for p in directory.iterdir()] == [autostart.AUTOSTART_FILENAME]


def test_install_creates_a_missing_directory_owner_only(home: Path) -> None:
    entry = autostart.install("/usr/bin/clip5")
    assert _mode(entry.parent) == 0o700


def test_install_follows_xdg_config_home(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / "cfg"))
    entry = autostart.install("/usr/bin/clip5")
    assert entry == home / "cfg" / "autostart" / autostart.AUTOSTART_FILENAME
    assert autostart.is_installed()


def test_install_falls_back_to_home_config(home: Path) -> None:
    entry = autostart.install("/usr/bin/clip5")
    assert entry == home / ".config" / "autostart" / autostart.AUTOSTART_FILENAME


def test_log_follows_xdg_state_home(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(home / "state"))
    log = create_log()
    log.info("started")
    assert log.path == home / "state" / "clip5" / "clip5.log"
    assert "started" in log.path.read_text()


def test_log_falls_back_to_home_state(home: Path) -> None:
    assert create_log().path == home / ".local" / "state" / "clip5" / "clip5.log"
