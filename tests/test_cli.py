"""Public CLI behavior for the Clip5 HUD shell."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import pytest

import clip5
from clip5.cli import Command, parse_command

ROOT = Path(__file__).resolve().parents[1]
DISPLAY_VARS = ("DISPLAY", "WAYLAND_DISPLAY", "GDK_BACKEND")


def run_cli(
    *args: str,
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    process_env = os.environ.copy()
    for name in DISPLAY_VARS:
        process_env.pop(name, None)
    if env is not None:
        process_env.update(env)
    return subprocess.run(
        [sys.executable, "-m", "clip5", *args],
        cwd=ROOT,
        env=process_env,
        capture_output=True,
        text=True,
        timeout=20,
    )


def test_version_is_available_without_a_display() -> None:
    result = run_cli("--version")

    assert result.returncode == 0
    assert result.stdout.strip() == f"clip5 {clip5.__version__}"
    assert result.stderr == ""


def test_version_is_available_when_native_wayland_is_requested() -> None:
    result = run_cli("--version", env={"GDK_BACKEND": "wayland"})

    assert result.returncode == 0
    assert result.stdout.strip() == f"clip5 {clip5.__version__}"


def test_native_wayland_backend_is_refused() -> None:
    result = run_cli(env={"DISPLAY": ":0", "GDK_BACKEND": "wayland"})

    assert result.returncode == 1
    message = result.stderr.lower()
    assert "gdk_backend" in message
    assert "xwayland" in message or "x11" in message
    assert "unset" in message or "set gdk_backend=x11" in message


def test_missing_display_is_refused() -> None:
    result = run_cli()

    assert result.returncode == 1
    message = result.stderr.lower()
    assert "display" in message
    assert "xwayland" in message or "x11" in message


def test_help_lists_every_command_without_a_display() -> None:
    result = run_cli("--help")

    assert result.returncode == 0
    for command in Command:
        assert f"--{command.value}" in result.stdout


def test_version_wins_over_a_command_and_needs_no_display() -> None:
    result = run_cli("--toggle", "--version")

    assert result.returncode == 0
    assert result.stdout.strip() == f"clip5 {clip5.__version__}"
    assert result.stderr == ""


def test_a_bare_launch_means_show() -> None:
    assert parse_command([]) is Command.SHOW


def test_every_command_option_maps_to_its_command() -> None:
    for command in Command:
        assert parse_command([f"--{command.value}"]) is command


def test_two_commands_cannot_be_combined() -> None:
    result = run_cli("--show", "--hide")

    assert result.returncode == 2
    assert "not allowed with" in result.stderr


def test_an_unknown_option_is_refused() -> None:
    result = run_cli("--nonsense")

    assert result.returncode == 2
    assert "unrecognized arguments" in result.stderr


@pytest.mark.parametrize("command", [f"--{item.value}" for item in Command])
def test_every_command_still_checks_the_x11_backend(command: str) -> None:
    result = run_cli(command)

    assert result.returncode == 1
    message = result.stderr.lower()
    assert "display" in message
    assert "xwayland" in message or "x11" in message
