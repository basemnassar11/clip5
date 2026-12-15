"""HUD visibility and command effects through the ClipController seam.

Clip5 starts hidden: the HUD is shown by the show command, a plain launch, or
a cold toggle. Hiding must not stop Capture, and Pause, Clear, and the other
history commands must never change visibility.
"""

from __future__ import annotations

from collections.abc import Callable

from conftest import ControllerHarness


def recents_text(harness: ControllerHarness) -> list[str]:
    return [entry.text for entry in harness.controller.snapshot().recents]


def test_controller_starts_hidden(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    assert harness.controller.snapshot().visible is False
    assert harness.states == []


def test_show_makes_the_hud_visible_and_notifies_subscribers(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.states.clear()

    harness.controller.show()

    assert harness.controller.snapshot().visible is True
    assert harness.states == [harness.controller.snapshot()]


def test_hide_makes_the_hud_invisible_and_notifies_subscribers(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.controller.show()
    harness.states.clear()

    harness.controller.hide()

    state = harness.controller.snapshot()
    assert state.visible is False
    assert harness.states == [state]


def test_a_cold_toggle_shows_the_hud(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    harness.controller.toggle_visible()

    assert harness.controller.snapshot().visible is True


def test_toggle_flips_visibility_on_every_call(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    harness.controller.toggle_visible()
    first = harness.controller.snapshot().visible
    harness.controller.toggle_visible()
    second = harness.controller.snapshot().visible
    harness.controller.toggle_visible()
    third = harness.controller.snapshot().visible

    assert (first, second, third) == (True, False, True)


def test_show_and_hide_are_idempotent(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    harness.controller.hide()
    assert harness.states == []

    harness.controller.show()
    harness.controller.show()

    assert len(harness.states) == 1
    assert harness.states[0].visible is True


def test_hiding_keeps_capturing_clipboard_text(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.controller.show()
    harness.controller.hide()

    harness.monitor.emit("copied while hidden")

    assert recents_text(harness) == ["copied while hidden"]
    assert harness.monitor.stop_count == 0


def test_copy_back_while_hidden_leaves_visibility_alone(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("systemctl status")

    harness.controller.copy_back("systemctl status")

    assert harness.clipboard.writes == ["systemctl status"]
    assert harness.controller.snapshot().visible is False


def test_pause_resume_and_clear_do_not_change_visibility(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("docker compose up")
    harness.controller.show()
    harness.states.clear()

    harness.controller.pause()
    harness.controller.resume()
    harness.controller.clear_all()

    assert harness.controller.snapshot().visible is True
    assert all(state.visible for state in harness.states)


def test_visibility_changes_do_not_reset_entries_or_pause(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("first")
    harness.controller.pause()

    harness.controller.show()
    harness.controller.hide()

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.recents] == ["first"]
    assert state.paused is True


def test_content_free_events_record_skips_without_clipboard_text(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    events: list[str] = []
    harness = make_controller(event_log=events.append)
    secret = "-----BEGIN OPENSSH PRIVATE KEY-----\nAAAA\n-----END OPENSSH PRIVATE KEY-----"

    harness.monitor.emit(secret)
    harness.monitor.emit("   ")
    harness.controller.pause()
    harness.monitor.emit("paused text")
    harness.controller.resume()
    harness.controller.copy_back("copy guard")
    harness.monitor.emit("copy guard")

    assert events == [
        "capture-skipped:sensitive",
        "capture-skipped:ineligible",
        "capture-skipped:pause",
        "capture-skipped:loop-guard",
    ]
    assert all("OPENSSH" not in event for event in events)
    assert all("paused text" not in event for event in events)
    assert all("copy guard" not in event for event in events)


def test_events_are_only_emitted_for_decisions_that_skipped_a_capture(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    events: list[str] = []
    harness = make_controller(event_log=events.append)

    harness.monitor.emit("accepted text")
    harness.controller.show()
    harness.controller.pause()
    harness.controller.resume()

    assert events == []


def test_a_fresh_controller_starts_expanded(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    assert make_controller().controller.snapshot().collapsed is False


def test_collapse_and_expand_notify_subscribers(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.states.clear()

    harness.controller.collapse()
    harness.controller.expand()

    assert [state.collapsed for state in harness.states] == [True, False]


def test_hiding_and_showing_a_pill_brings_back_the_pill(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.controller.show()

    harness.controller.collapse()
    harness.controller.hide()
    harness.controller.show()

    assert harness.controller.snapshot().collapsed is True
