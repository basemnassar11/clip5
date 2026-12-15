"""Custom Recents Capacity and Pin Limit through the ClipController seam."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from clip5 import constants
from clip5.config import Config
from conftest import ControllerHarness

Make = Callable[..., ControllerHarness]


def capture(harness: ControllerHarness, *texts: str) -> None:
    for text in texts:
        harness.clock.advance(1)
        harness.monitor.emit(text)


@pytest.mark.parametrize("capacity", [3, 12])
def test_a_capture_beyond_the_recents_capacity_evicts_the_oldest(
    make_controller: Make, capacity: int
) -> None:
    harness = make_controller(config=Config(recents_capacity=capacity))
    texts = [f"t{n}" for n in range(capacity + 1)]

    capture(harness, *texts)

    state = harness.controller.snapshot()
    assert [e.text for e in state.recents] == texts[::-1][:capacity]
    assert state.recents_capacity == capacity


def test_pinning_beyond_the_pin_limit_is_refused_with_the_notice(make_controller: Make) -> None:
    harness = make_controller(config=Config(pin_limit=2))
    capture(harness, "a", "b", "c")

    assert harness.controller.pin("a")
    assert harness.controller.pin("b")
    assert not harness.controller.pin("c")

    state = harness.controller.snapshot()
    assert state.notice == constants.PIN_LIMIT_NOTICE
    assert [e.text for e in state.pins] == ["b", "a"]
    assert state.pin_limit == 2
    assert state.pin_limit_reached


def test_restart_with_lower_limits_trims_recents_and_keeps_every_pin(
    make_controller: Make, history_path: Path
) -> None:
    history_path.parent.mkdir(mode=0o700, parents=True)
    history_path.write_text(
        json.dumps(
            {
                "version": 1,
                "pins": [{"text": f"pin-{n}", "captured_at": n, "pinned_at": n} for n in range(4)],
                "recents": [{"text": f"recent-{n}", "captured_at": n} for n in range(4)],
            }
        ),
        encoding="utf-8",
    )

    harness = make_controller(config=Config(recents_capacity=2, pin_limit=2))

    state = harness.controller.snapshot()
    assert [e.text for e in state.pins] == [f"pin-{n}" for n in range(4)]
    assert [e.text for e in state.recents] == ["recent-0", "recent-1"]
    assert not harness.controller.pin("recent-0")
    assert harness.controller.snapshot().notice == constants.PIN_LIMIT_NOTICE
