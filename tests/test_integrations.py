"""Shared shortcut/autostart toggles, driven against a temporary home directory."""

from __future__ import annotations

import stat
from pathlib import Path

import pytest

from clip5 import autostart, integrations, shortcuts

FAKE_GSETTINGS = """#!/bin/sh
# Minimal gsettings stand-in that keeps its state under $HOME.
store="$HOME/.fake-gsettings"; mkdir -p "$store"
cmd="$1"; schema="$2"; key="$3"
file="$store/$(printf '%s__%s' "$schema" "$key" | tr '/:' '__')"
case "$cmd" in
  get) if [ -f "$file" ]; then cat "$file"; elif [ "$key" = custom-keybindings ]; then echo "@as []"; else echo "''"; fi ;;
  set) printf '%s' "$4" > "$file" ;;
  reset) rm -f "$file" ;;
  *) exit 1 ;;
esac
"""


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "gsettings"
    fake.write_text(FAKE_GSETTINGS)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    launcher = bin_dir / "clip5"
    launcher.write_text("#!/bin/sh\n")
    launcher.chmod(0o755)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    return tmp_path


def test_autostart_install_state_and_remove(home: Path) -> None:
    assert integrations.autostart_installed() is False
    integrations.install_autostart()
    assert integrations.autostart_installed() is True
    entry = (home / ".config/autostart" / autostart.AUTOSTART_FILENAME).read_text()
    assert f"Exec={home}/bin/clip5\n" in entry
    integrations.remove_autostart()
    assert integrations.autostart_installed() is False


def test_shortcut_install_state_and_remove(home: Path) -> None:
    assert integrations.shortcut_installed() is False
    integrations.install_shortcut()
    assert integrations.shortcut_installed() is True
    command = shortcuts._get(shortcuts.CUSTOM_SCHEMA, "command", None)
    assert command == f"'{home}/bin/clip5 --toggle'"
    integrations.remove_shortcut()
    assert integrations.shortcut_installed() is False


def test_toggles_flip_state_and_report_it(home: Path) -> None:
    assert integrations.toggle_shortcut() is True
    assert integrations.shortcut_installed() is True
    assert integrations.toggle_shortcut() is False
    assert integrations.toggle_autostart() is True
    assert integrations.autostart_installed() is True
    assert integrations.toggle_autostart() is False


def test_failed_toggle_reports_actual_state(home: Path) -> None:
    (home / ".config").write_text("not a directory")  # autostart cannot be written
    assert integrations.toggle_autostart() is False
