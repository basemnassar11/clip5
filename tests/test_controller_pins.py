"""Pins, per-Entry delete, and Clear All through the ClipController seam."""

from __future__ import annotations

import json
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

import pytest

from clip5 import constants
from clip5.engine import HistoryEngine
from clip5.storage import HistoryStore
from conftest import ControllerHarness


def recents_text(harness: ControllerHarness) -> list[str]:
    return [entry.text for entry in harness.controller.snapshot().recents]


def pins_text(harness: ControllerHarness) -> list[str]:
    return [entry.text for entry in harness.controller.snapshot().pins]


def capture(harness: ControllerHarness, *texts: str) -> None:
    for text in texts:
        harness.clock.advance(1.0)
        harness.monitor.emit(text)


def read_history(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def pin_five(harness: ControllerHarness, prefix: str = "pin") -> list[str]:
    texts = [f"{prefix} {number}" for number in range(5)]
    for text in texts:
        capture(harness, text)
        assert harness.controller.pin(text) is True
    return texts


def test_pinning_moves_an_entry_out_of_recents_into_pins(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "first", "second", "third")
    harness.states.clear()

    accepted = harness.controller.pin("second")

    state = harness.controller.snapshot()
    assert accepted is True
    assert [entry.text for entry in state.pins] == ["second"]
    assert [entry.text for entry in state.recents] == ["third", "first"]
    assert harness.states == [state]


def test_pins_are_listed_most_recently_pinned_first(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "alpha", "beta", "gamma")

    harness.controller.pin("alpha")
    harness.controller.pin("gamma")
    harness.controller.pin("beta")

    assert pins_text(harness) == ["beta", "gamma", "alpha"]


def test_pinning_the_same_text_twice_keeps_one_pin(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "repeat")
    harness.controller.pin("repeat")

    accepted = harness.controller.pin("repeat")

    assert accepted is True
    assert pins_text(harness) == ["repeat"]
    assert recents_text(harness) == []
    assert harness.states[-1] == harness.controller.snapshot()


def test_pinning_unknown_text_is_a_no_op(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "known")
    harness.states.clear()

    accepted = harness.controller.pin("unknown")

    assert accepted is False
    assert pins_text(harness) == []
    assert recents_text(harness) == ["known"]
    assert harness.states == []


def test_pinning_at_the_pin_limit_is_refused(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    pinned = pin_five(harness)
    capture(harness, "overflow")
    harness.states.clear()

    accepted = harness.controller.pin("overflow")

    state = harness.controller.snapshot()
    assert accepted is False
    assert [entry.text for entry in state.pins] == list(reversed(pinned))
    assert len(state.pins) == constants.PINS_CAPACITY == 5
    assert state.recents[0].text == "overflow"


def test_pinning_after_unpinning_is_accepted_again(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    pin_five(harness)
    harness.controller.unpin("pin 0")
    capture(harness, "replacement")

    accepted = harness.controller.pin("replacement")

    assert accepted is True
    assert len(harness.controller.snapshot().pins) == 5
    assert "replacement" in pins_text(harness)


def test_pins_do_not_consume_recents_slots(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "kept")
    harness.controller.pin("kept")

    capture(harness, *(f"entry {number}" for number in range(6)))

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.pins] == ["kept"]
    assert [entry.text for entry in state.recents] == [
        "entry 5",
        "entry 4",
        "entry 3",
        "entry 2",
        "entry 1",
    ]


def test_pinned_entries_survive_more_than_five_new_captures(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "protected")
    harness.controller.pin("protected")

    capture(harness, *(f"new {number}" for number in range(7)))

    assert pins_text(harness) == ["protected"]
    assert "protected" not in recents_text(harness)


def test_unpinning_returns_the_entry_to_the_front_of_recents(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "alpha", "beta")
    harness.controller.pin("alpha")
    harness.states.clear()

    accepted = harness.controller.unpin("alpha")

    state = harness.controller.snapshot()
    assert accepted is True
    assert state.pins == ()
    assert [entry.text for entry in state.recents] == ["alpha", "beta"]
    assert harness.states == [state]


def test_unpinning_into_a_full_recents_evicts_the_oldest_entry(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "e0", "e1", "e2", "e3", "e4")
    harness.controller.pin("e4")
    capture(harness, "fresh")
    assert recents_text(harness) == ["fresh", "e3", "e2", "e1", "e0"]

    harness.controller.unpin("e4")

    assert recents_text(harness) == ["e4", "fresh", "e3", "e2", "e1"]


def test_unpinning_unknown_text_is_a_no_op(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "known")
    harness.states.clear()

    assert harness.controller.unpin("known") is False
    assert harness.states == []
    assert recents_text(harness) == ["known"]


def test_capturing_text_that_is_pinned_keeps_it_pinned_without_a_recent(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "pinned text")
    harness.controller.pin("pinned text")

    capture(harness, "pinned text")

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.pins] == ["pinned text"]
    assert state.recents == ()
    assert state.count == 1


def test_deduplication_is_global_and_exact_across_pins_and_recents(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "shared", "other")
    harness.controller.pin("shared")

    capture(harness, "shared ", "SHARED", "shared", "other")

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.pins] == ["shared"]
    assert [entry.text for entry in state.recents] == ["other", "SHARED", "shared "]
    assert [entry.text for entry in state.recents].count("shared") == 0


def test_capturing_a_recent_while_a_pin_exists_still_promotes_it(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "pin me", "alpha", "beta")
    harness.controller.pin("pin me")

    capture(harness, "alpha")

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.pins] == ["pin me"]
    assert [entry.text for entry in state.recents] == ["alpha", "beta"]


def test_deleting_a_recent_does_not_copy_back(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "first", "second", "third")
    harness.states.clear()

    accepted = harness.controller.delete("second")

    state = harness.controller.snapshot()
    assert accepted is True
    assert [entry.text for entry in state.recents] == ["third", "first"]
    assert state.copied_text is None
    assert harness.clipboard.writes == []
    assert harness.states == [state]


def test_deleting_a_pin_does_not_copy_back(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "keep", "drop")
    harness.controller.pin("drop")
    harness.controller.pin("keep")
    harness.states.clear()

    accepted = harness.controller.delete("drop")

    state = harness.controller.snapshot()
    assert accepted is True
    assert [entry.text for entry in state.pins] == ["keep"]
    assert harness.clipboard.writes == []
    assert harness.states == [state]


def test_deleting_unknown_text_is_a_no_op(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "known")
    harness.states.clear()

    assert harness.controller.delete("missing") is False
    assert harness.states == []


def test_deleting_keeps_the_copy_back_confirmation_untouched(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "copied", "removed")
    harness.controller.copy_back("copied")

    harness.controller.delete("removed")

    assert harness.controller.snapshot().copied_text == "copied"


def test_clear_all_empties_pins_and_recents(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "alpha", "beta", "gamma")
    harness.controller.pin("alpha")
    harness.states.clear()

    harness.controller.clear_all()

    state = harness.controller.snapshot()
    assert state.pins == ()
    assert state.recents == ()
    assert state.count == 0
    assert harness.states == [state]


def test_clear_all_on_an_empty_history_does_not_notify(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.states.clear()

    harness.controller.clear_all()

    assert harness.states == []


def test_pinning_schedules_the_debounced_save(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()
    capture(harness, "pinned")
    harness.controller.clear_confirmation()
    harness.controller.flush()
    history_path.unlink()
    harness.scheduler.delays.clear()

    harness.controller.pin("pinned")

    assert not history_path.exists()
    assert harness.scheduler.delays[-1] == pytest.approx(constants.SAVE_DEBOUNCE_SECONDS)

    harness.scheduler.advance(constants.SAVE_DEBOUNCE_SECONDS)

    document = read_history(history_path)
    assert [item["text"] for item in document["pins"]] == ["pinned"]
    assert document["recents"] == []


def test_deleting_persists_after_the_debounce_window(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()
    capture(harness, "keep", "drop")
    harness.controller.flush()
    assert [item["text"] for item in read_history(history_path)["recents"]] == ["drop", "keep"]

    harness.controller.delete("drop")
    assert [item["text"] for item in read_history(history_path)["recents"]] == ["drop", "keep"]

    harness.scheduler.advance(constants.SAVE_DEBOUNCE_SECONDS)

    assert [item["text"] for item in read_history(history_path)["recents"]] == ["keep"]


def test_clear_all_persists_and_flush_writes_it_immediately(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()
    capture(harness, "alpha", "beta")
    harness.controller.pin("alpha")
    harness.controller.flush()

    harness.controller.clear_all()
    harness.controller.flush()

    document = read_history(history_path)
    assert document["pins"] == []
    assert document["recents"] == []


def test_pins_are_restored_after_restart(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    first = make_controller()
    capture(first, "kept", "recent one", "recent two")
    first.controller.pin("kept")
    first.controller.stop()

    restarted = make_controller(history_store=HistoryStore(history_path))

    state = restarted.controller.snapshot()
    assert [entry.text for entry in state.pins] == ["kept"]
    assert [entry.text for entry in state.recents] == ["recent two", "recent one"]


def test_restored_pins_are_still_pins_after_capturing_the_same_text(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    first = make_controller()
    capture(first, "durable pin")
    first.controller.pin("durable pin")
    first.controller.stop()

    restarted = make_controller(history_store=HistoryStore(history_path))
    capture(restarted, "durable pin")

    state = restarted.controller.snapshot()
    assert [entry.text for entry in state.pins] == ["durable pin"]
    assert state.recents == ()


def test_a_restored_pinned_text_never_becomes_a_recent(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    first = make_controller()
    capture(first, "old pin")
    first.controller.pin("old pin")
    first.controller.stop()

    restarted = make_controller(history_store=HistoryStore(history_path))
    capture(restarted, "old pin", "fresh item")

    state = restarted.controller.snapshot()
    assert [entry.text for entry in state.pins] == ["old pin"]
    assert [entry.text for entry in state.recents] == ["fresh item"]


def test_pinning_records_pinned_at_and_unpinning_clears_it(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "pin time")
    pinned_at = harness.clock.now

    assert harness.controller.pin("pin time") is True

    (pin,) = harness.controller.snapshot().pins
    assert pin.pinned_at == pinned_at

    assert harness.controller.unpin("pin time") is True

    (recent,) = harness.controller.snapshot().recents
    assert recent.pinned_at is None


def test_capturing_a_pin_does_not_rewrite_history(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()
    capture(harness, "pinned")
    harness.controller.pin("pinned")
    harness.controller.flush()
    history_path.unlink()
    delays_before = len(harness.scheduler.delays)

    capture(harness, "pinned")

    assert len(harness.scheduler.delays) == delays_before
    harness.controller.flush()
    assert not history_path.exists()


def test_copy_back_failure_exposes_an_error_and_recovers(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    capture(harness, "copy fail")
    harness.clipboard.fail = True

    harness.controller.copy_back("copy fail")

    state = harness.controller.snapshot()
    assert state.notice == "Copy failed"
    assert state.copied_text is None

    harness.clipboard.fail = False
    harness.controller.copy_back("copy fail")

    state = harness.controller.snapshot()
    assert state.notice is None
    assert state.copied_text == "copy fail"
    assert harness.clipboard.writes == ["copy fail"]


def test_pin_limit_reached_follows_the_engines_pin_limit(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    assert harness.controller.snapshot().pin_limit_reached is False

    texts = pin_five(harness)
    assert harness.controller.snapshot().pin_limit_reached is True

    harness.controller.delete(texts[0])
    assert harness.controller.snapshot().pin_limit_reached is False


def test_pin_limit_reached_honours_a_non_default_pin_limit(
    make_controller: Callable[..., ControllerHarness],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The controller builds its own engine; give that engine a smaller Pin Limit.
    monkeypatch.setattr(
        "clip5.controller.HistoryEngine", partial(HistoryEngine, pin_capacity=2)
    )
    harness = make_controller()
    capture(harness, "a", "b", "c")

    harness.controller.pin("a")
    assert harness.controller.snapshot().pin_limit_reached is False
    harness.controller.pin("b")
    assert harness.controller.snapshot().pin_limit_reached is True
    assert harness.controller.pin("c") is False
