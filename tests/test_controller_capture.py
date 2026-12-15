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


def test_loop_guard_suppresses_only_the_next_event_when_it_matches(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("make build")
    harness.controller.copy_back("make build")
    harness.clock.advance(0.5)

    harness.monitor.emit("make build")
    harness.monitor.emit("make build")

    (entry,) = harness.controller.snapshot().recents
    assert entry.text == "make build"
    assert entry.captured_at == harness.clock.now


def test_any_next_event_consumes_the_loop_guard_so_a_later_match_is_captured(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("A")
    harness.controller.copy_back("A")
    harness.clock.advance(0.5)
    harness.monitor.emit("B")

    harness.clock.advance(0.5)
    harness.monitor.emit("A")

    (newest, *_rest) = harness.controller.snapshot().recents
    assert newest.text == "A"
    assert newest.captured_at == harness.clock.now


def test_the_loop_guard_is_consumed_by_an_event_even_while_paused(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("A")
    harness.controller.copy_back("A")
    harness.controller.pause()
    harness.monitor.emit("B")
    harness.controller.resume()

    harness.clock.advance(0.5)
    harness.monitor.emit("A")

    assert harness.controller.snapshot().recents[0].captured_at == harness.clock.now


def test_loop_guard_expires_so_a_later_intentional_copy_is_captured(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("make build")
    original = harness.controller.snapshot().recents[0]
    harness.controller.copy_back("make build")

    harness.clock.advance(2.1)
    harness.monotonic.advance(2.1)
    harness.monitor.emit("make build")

    (entry,) = harness.controller.snapshot().recents
    assert entry.text == "make build"
    assert entry.captured_at == harness.clock.now
    assert entry.captured_at > original.captured_at


def test_entry_times_follow_the_wall_clock_and_loop_guard_the_monotonic_clock(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("make build")
    harness.controller.copy_back("make build")

    harness.clock.advance(3600.0)  # wall clock jumps; the Loop Guard must not notice
    harness.monitor.emit("make build")
    assert harness.controller.snapshot().recents[0].captured_at == 1000.0

    harness.controller.copy_back("make build")
    harness.monotonic.advance(2.1)  # monotonic time passes; wall time stands still
    harness.monitor.emit("make build")
    assert harness.controller.snapshot().recents[0].captured_at == harness.clock.now


def test_capturing_existing_text_promotes_it_to_the_front_without_duplicating(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    for text in ("first", "second", "third"):
        harness.monitor.emit(text)
        harness.clock.advance(1.0)
    harness.states.clear()

    harness.monitor.emit("first")

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.recents] == ["first", "third", "second"]
    assert len(state.recents) == 3
    assert state.recents[0].captured_at == harness.clock.now
    assert harness.states == [state]


def test_consecutive_identical_captures_produce_one_entry(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    harness.monitor.emit("git status")
    harness.clock.advance(1.0)
    harness.monitor.emit("git status")

    (entry,) = harness.controller.snapshot().recents
    assert entry.text == "git status"
    assert entry.captured_at == harness.clock.now
    assert harness.controller.snapshot().count == 1


def test_promoting_the_oldest_entry_moves_it_to_the_front_and_keeps_five(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    for number in range(5):
        harness.monitor.emit(f"entry {number}")
        harness.clock.advance(1.0)

    harness.monitor.emit("entry 0")

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.recents] == [
        "entry 0",
        "entry 4",
        "entry 3",
        "entry 2",
        "entry 1",
    ]
    assert state.recents[0].captured_at == harness.clock.now
    assert state.count == 5


def test_promoting_the_oldest_entry_below_capacity_does_not_duplicate_it(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    for text in ("alpha", "beta", "gamma"):
        harness.monitor.emit(text)
        harness.clock.advance(1.0)

    harness.monitor.emit("alpha")

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.recents] == ["alpha", "gamma", "beta"]
    assert state.count == 3


def test_promotion_then_a_new_capture_evicts_the_oldest_entry(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    for number in range(5):
        harness.monitor.emit(f"entry {number}")
        harness.clock.advance(1.0)

    harness.monitor.emit("entry 2")
    harness.monitor.emit("entry 5")

    assert recents_text(harness) == [
        "entry 5",
        "entry 2",
        "entry 4",
        "entry 3",
        "entry 1",
    ]


def test_deduplication_matches_text_exactly_and_stores_it_verbatim(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    harness.monitor.emit("make test")
    harness.monitor.emit("make test ")
    harness.monitor.emit("MAKE TEST")

    assert recents_text(harness) == ["MAKE TEST", "make test ", "make test"]


def test_snapshot_reflects_the_observable_state(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    initial = harness.controller.snapshot()
    assert initial.recents == ()
    assert initial.pins == ()
    assert initial.paused is False
    assert initial.copied_text is None
    assert initial.visible is False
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


def test_copy_back_during_pause_never_blocks_a_real_copy_after_resume(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("git status")
    harness.controller.pause()
    harness.controller.copy_back("git status")
    harness.monitor.emit("git status")  # the echo, consumed even while paused
    harness.controller.resume()
    harness.clock.advance(1.0)

    harness.monotonic.advance(0.5)  # still inside the Loop Guard window
    harness.monitor.emit("git status")

    (entry,) = harness.controller.snapshot().recents
    assert entry.captured_at == harness.clock.now


def test_failed_copy_back_never_blocks_the_next_real_copy(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("git status")
    harness.monitor.emit("git diff")
    harness.clipboard.fail = True
    harness.controller.copy_back("git status")
    harness.clock.advance(1.0)

    harness.monitor.emit("git status")

    assert recents_text(harness) == ["git status", "git diff"]
    assert harness.controller.snapshot().recents[0].captured_at == harness.clock.now


def test_the_echo_of_a_successful_copy_back_is_never_captured_paused_or_not(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("one")
    harness.monitor.emit("two")

    harness.controller.copy_back("one")
    harness.monitor.emit("one")
    assert recents_text(harness) == ["two", "one"]

    harness.controller.pause()
    harness.controller.copy_back("one")
    harness.monitor.emit("one")
    harness.controller.resume()
    assert recents_text(harness) == ["two", "one"]


def test_copying_text_that_is_already_a_pin_logs_the_reason_and_leaves_it_unchanged(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    events: list[str] = []
    harness = make_controller(event_log=events.append)
    harness.monitor.emit("token")
    harness.controller.pin("token")
    (pin,) = harness.controller.snapshot().pins
    harness.clock.advance(5.0)

    harness.monitor.emit("token")

    state = harness.controller.snapshot()
    assert state.pins == (pin,)
    assert state.recents == ()
    assert events == ["capture-skipped:duplicate-of-pin"]
