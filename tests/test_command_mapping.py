"""Each CLI Command causes the right ClipController change, with no GTK involved."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from conftest import ControllerHarness

from clip5.cli import Command, apply_command


def seeded(make_controller: Callable[..., ControllerHarness]) -> ControllerHarness:
    harness = make_controller()
    harness.monitor.emit("alpha")
    return harness


@pytest.mark.parametrize(
    ("command", "setup", "check"),
    [
        (Command.SHOW, [], lambda s: s.visible),
        (Command.HIDE, [Command.SHOW], lambda s: not s.visible),
        (Command.TOGGLE, [], lambda s: s.visible),
        (Command.TOGGLE, [Command.SHOW], lambda s: not s.visible),
        (Command.PAUSE, [], lambda s: s.paused),
        (Command.RESUME, [Command.PAUSE], lambda s: not s.paused),
        (Command.CLEAR, [], lambda s: s.count == 0),
    ],
)
def test_command_changes_controller_state(
    make_controller: Callable[..., ControllerHarness],
    command: Command,
    setup: list[Command],
    check: Callable[..., bool],
) -> None:
    harness = seeded(make_controller)
    for earlier in setup:
        apply_command(harness.controller, earlier)

    apply_command(harness.controller, command)

    assert check(harness.controller.snapshot())

