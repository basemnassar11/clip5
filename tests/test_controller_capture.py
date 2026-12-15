"""Capture and Copy-back behavior through the ClipController seam."""

from __future__ import annotations

from collections.abc import Callable

from conftest import ControllerHarness

ENTRY_LIMIT_BYTES = 64 * 1024


def recents_text(harness: ControllerHarness) -> list[str]:
    return [entry.text for entry in harness.controller.snapshot().recents]


def test_capture_adds_one_entry_and_notifies_subscribers(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    harness.monitor.emit("echo hello")

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.recents] == ["echo hello"]
    assert state.recents[0].captured_at == harness.clock.now
    assert harness.states == [state]


def test_capture_keeps_entries_newest_first(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    for text in ("first", "second", "third"):
        harness.monitor.emit(text)
        harness.clock.advance(1.0)

    assert recents_text(harness) == ["third", "second", "first"]


def test_capture_keeps_at_most_five_entries(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    for number in range(7):
        harness.monitor.emit(f"entry {number}")

    assert recents_text(harness) == [
        "entry 6",
        "entry 5",
        "entry 4",
        "entry 3",
        "entry 2",
    ]


def test_capture_ignores_blank_whitespace_nul_oversized_and_non_text_payloads(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    payloads = (
        "",
        " \t\n ",
        "before\x00after",
        "x" * (ENTRY_LIMIT_BYTES + 1),
        None,
        b"raw bytes",
        object(),
    )
    for payload in payloads:
        harness.monitor.emit(payload)

    assert harness.controller.snapshot().recents == ()
    assert harness.states == []


def test_capture_accepts_exactly_sixty_four_kibibytes(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    payload = "x" * ENTRY_LIMIT_BYTES

    harness.monitor.emit(payload)

    assert recents_text(harness) == [payload]


def test_capture_stores_accepted_text_verbatim(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    payload = '  printf \'%s\\n\' "$HOME"\n\n\tsecond line  '

    harness.monitor.emit(payload)

    assert harness.controller.snapshot().recents[0].text == payload


def test_copy_back_writes_exact_text_and_sets_confirmation(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    payload = "  make test  "
    harness.monitor.emit(payload)
    harness.states.clear()

    harness.controller.copy_back(payload)

    assert harness.clipboard.writes == [payload]
    state = harness.controller.snapshot()
    assert state.copied_text == payload
    assert [entry.text for entry in state.recents] == [payload]
    assert harness.states == [state]


def test_clear_confirmation_resets_the_confirmation_state(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("docker compose up")
    harness.controller.copy_back("docker compose up")
    harness.states.clear()

    harness.controller.clear_confirmation()

    assert harness.controller.snapshot().copied_text is None
    assert harness.states[-1].copied_text is None


def test_copy_back_does_not_reorder_entries(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    for text in ("first", "second", "third"):
        harness.monitor.emit(text)
        harness.clock.advance(1.0)

    harness.controller.copy_back("first")

    assert recents_text(harness) == ["third", "second", "first"]


def test_matching_clipboard_event_after_copy_back_is_suppressed(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("git status")
    harness.controller.copy_back("git status")
    harness.states.clear()

    harness.monitor.emit("git status")

    assert recents_text(harness) == ["git status"]
    assert harness.states == []


def test_different_text_after_copy_back_is_still_captured(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("git status")
    harness.controller.copy_back("git status")

    harness.monitor.emit("git diff")

    assert recents_text(harness) == ["git diff", "git status"]


def test_loop_guard_suppresses_only_the_next_matching_event(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("make build")
    harness.controller.copy_back("make build")

    harness.monitor.emit("make build")
    harness.monitor.emit("make build")

    assert recents_text(harness) == ["make build", "make build"]


def test_loop_guard_expires_so_a_later_intentional_copy_is_captured(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("make build")
    harness.controller.copy_back("make build")

    harness.clock.advance(2.1)
    harness.monitor.emit("make build")

    assert recents_text(harness) == ["make build", "make build"]


def test_snapshot_reflects_the_observable_state(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    initial = harness.controller.snapshot()
    assert initial.recents == ()
    assert initial.pins == ()
    assert initial.paused is False
    assert initial.copied_text is None
    assert initial.visible is True
    assert initial.count == 0

    harness.monitor.emit("journalctl -xe")
    captured = harness.controller.snapshot()
    assert captured.count == 1
    assert captured.copied_text is None

    harness.controller.copy_back("journalctl -xe")
    copied = harness.controller.snapshot()
    assert copied.copied_text == "journalctl -xe"

    harness.controller.clear_confirmation()
    assert harness.controller.snapshot().copied_text is None


def test_start_and_stop_control_the_clipboard_monitor(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    assert harness.monitor.start_count == 1

    harness.controller.stop()

    assert harness.monitor.stop_count == 1
