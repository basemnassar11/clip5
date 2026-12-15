"""Notices owned by the controller, observed through the snapshot."""

from __future__ import annotations

from collections.abc import Callable

from clip5 import constants
from clip5.hud_presentation import present
from conftest import ControllerHarness

Make = Callable[..., ControllerHarness]


def capture(harness: ControllerHarness, *texts: str) -> None:
    for text in texts:
        harness.clock.advance(1.0)
        harness.monitor.emit(text)


def fill_pins(harness: ControllerHarness) -> None:
    for n in range(constants.PINS_CAPACITY):
        capture(harness, f"pin {n}")
        harness.controller.pin(f"pin {n}")


def notice(harness: ControllerHarness) -> str | None:
    return harness.controller.snapshot().notice


def test_pinning_at_the_pin_limit_sets_the_notice_and_it_expires(make_controller: Make) -> None:
    harness = make_controller()
    fill_pins(harness)
    capture(harness, "overflow")

    harness.controller.pin("overflow")

    assert notice(harness) == "Pin limit reached"
    harness.scheduler.advance(constants.NOTICE_SECONDS)
    assert notice(harness) is None


def test_pinning_text_that_is_not_an_entry_sets_no_notice(make_controller: Make) -> None:
    harness = make_controller()
    fill_pins(harness)
    harness.states.clear()

    harness.controller.pin("evicted before the click")

    assert notice(harness) is None
    assert harness.states == []


def test_second_copy_failure_lasts_its_full_time(make_controller: Make) -> None:
    harness = make_controller()
    harness.clipboard.fail = True
    harness.controller.copy_back("x")
    assert notice(harness) == constants.COPY_FAILED_NOTICE
    harness.scheduler.advance(constants.NOTICE_SECONDS * 0.6)

    harness.controller.copy_back("x")
    harness.scheduler.advance(constants.NOTICE_SECONDS * 0.6)  # first timer fires

    assert notice(harness) == constants.COPY_FAILED_NOTICE
    harness.scheduler.advance(constants.NOTICE_SECONDS * 0.5)
    assert notice(harness) is None


def test_successful_copy_back_clears_copy_failed(make_controller: Make) -> None:
    harness = make_controller()
    harness.clipboard.fail = True
    harness.controller.copy_back("x")
    harness.clipboard.fail = False

    harness.controller.copy_back("x")

    assert notice(harness) is None


def test_a_notice_appears_once_and_new_captures_do_not_restart_it(make_controller: Make) -> None:
    harness = make_controller()
    harness.clipboard.fail = True
    harness.controller.copy_back("x")
    timers = len(harness.scheduler.delays)

    capture(harness, "new capture")

    assert present(harness.controller.snapshot()).notice == constants.COPY_FAILED_NOTICE
    assert all(present(state).notice == constants.COPY_FAILED_NOTICE for state in harness.states[-2:])
    assert [t for t in harness.scheduler.delays[timers:] if t == constants.NOTICE_SECONDS] == []


def test_clear_confirmation_clears_a_notice_and_notifies(make_controller: Make) -> None:
    harness = make_controller()
    harness.clipboard.fail = True
    harness.controller.copy_back("x")
    harness.states.clear()

    harness.controller.clear_confirmation()

    assert notice(harness) is None
    assert [state.notice for state in harness.states] == [None]


def test_a_cleared_notices_timer_does_not_expire_the_next_one(make_controller: Make) -> None:
    harness = make_controller()
    harness.clipboard.fail = True
    harness.controller.copy_back("x")
    harness.scheduler.advance(constants.NOTICE_SECONDS * 0.6)
    harness.controller.clear_confirmation()

    harness.controller.copy_back("x")
    harness.scheduler.advance(constants.NOTICE_SECONDS * 0.6)  # the first timer fires

    assert notice(harness) == constants.COPY_FAILED_NOTICE
