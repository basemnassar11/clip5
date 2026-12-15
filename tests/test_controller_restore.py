"""Restore policy through the ClipController seam, with a history file on disk."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from clip5.storage import HistoryStore
from conftest import ControllerHarness

Make = Callable[..., ControllerHarness]


def entry(text: object, captured_at: object = 0, **extra: object) -> dict[str, object]:
    return {"text": text, "captured_at": captured_at, **extra}


def write_history(path: Path, pins: list[object], recents: list[object]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    document = {"version": 1, "pins": pins, "recents": recents}
    path.write_text(json.dumps(document), encoding="utf-8")


def test_more_than_five_pins_and_recents_restore_the_newest_five_of_each(
    make_controller: Make, history_path: Path
) -> None:
    write_history(
        history_path,
        pins=[entry(f"pin-{n}", n, pinned_at=n) for n in range(7)],
        recents=[entry(f"recent-{n}", n) for n in range(7)],
    )

    state = make_controller().controller.snapshot()

    assert [e.text for e in state.pins] == [f"pin-{n}" for n in range(5)]
    assert [e.text for e in state.recents] == [f"recent-{n}" for n in range(5)]


def test_text_in_both_pins_and_recents_restores_as_a_pin_only(
    make_controller: Make, history_path: Path
) -> None:
    write_history(
        history_path,
        pins=[entry("shared", 1, pinned_at=2), entry("shared", 3, pinned_at=4)],
        recents=[entry("shared", 5), entry("only-recent", 6), entry("only-recent", 7)],
    )

    state = make_controller().controller.snapshot()

    assert [e.text for e in state.pins] == ["shared"]
    assert [e.text for e in state.recents] == ["only-recent"]


def test_a_recent_matching_a_pin_dropped_by_the_pin_limit_stays_a_recent(
    make_controller: Make, history_path: Path
) -> None:
    write_history(
        history_path,
        pins=[entry(f"pin-{n}", n) for n in range(6)],
        recents=[entry("pin-5", 9)],
    )

    state = make_controller().controller.snapshot()

    assert [e.text for e in state.pins] == [f"pin-{n}" for n in range(5)]
    assert [e.text for e in state.recents] == ["pin-5"]


def test_a_pin_without_a_pin_time_gets_its_capture_time_and_recents_carry_none(
    make_controller: Make, history_path: Path
) -> None:
    write_history(
        history_path,
        pins=[entry("timed", 1, pinned_at=5), entry("untimed", 7)],
        recents=[entry("recent", 8, pinned_at=9)],
    )

    state = make_controller().controller.snapshot()

    assert [e.pinned_at for e in state.pins] == [5.0, 7.0]
    assert state.recents[0].pinned_at is None


def test_ineligible_entries_are_dropped_and_sensitive_text_is_still_restored(
    make_controller: Make, history_path: Path
) -> None:
    secret = "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----"
    write_history(
        history_path,
        pins=[entry("   ", 1), entry(5, 2), entry("nul\x00", 3), entry("ok-pin", 4)],
        recents=["not a mapping", entry("", 5), entry("x" * (64 * 1024 + 1), 6), entry(secret, 7)],
    )

    state = make_controller().controller.snapshot()

    assert [e.text for e in state.pins] == ["ok-pin"]
    assert [e.text for e in state.recents] == [secret]


def test_the_history_file_reader_leaves_deduplication_and_caps_to_the_model(
    history_path: Path,
) -> None:
    write_history(
        history_path,
        pins=[entry(f"pin-{n}", n) for n in range(7)] + [entry("pin-0", 9)],
        recents=[entry("pin-0", 1)] + [entry(f"r-{n}", n) for n in range(7)],
    )

    data = HistoryStore(history_path).load()

    assert len(data.pins) == 8
    assert len(data.recents) == 8


@pytest.mark.parametrize(
    "content",
    [
        '{"pins": [], "recents": []}',
        '{"version": 2, "pins": [], "recents": []}',
        '{"version": 1, "pins": []}',
        '{"version": 1, "recents": []}',
        '{"version": 1, "pins": {}, "recents": []}',
        '{"version": 1, "pins": [], "recents": {}}',
    ],
)
def test_a_history_with_the_wrong_shape_is_set_aside_and_the_app_starts_empty(
    make_controller: Make, history_path: Path, content: str
) -> None:
    history_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    history_path.write_text(content, encoding="utf-8")

    state = make_controller().controller.snapshot()

    assert state.pins == () and state.recents == ()
    assert not history_path.exists()
    (aside,) = history_path.parent.glob("history.json.corrupt-*")
    assert aside.read_text(encoding="utf-8") == content


def test_a_missing_or_unreadable_capture_time_restores_as_zero(
    make_controller: Make, history_path: Path
) -> None:
    write_history(
        history_path,
        pins=[entry("pin", "bad time")],
        recents=[entry("later", "later"), {"text": "missing"}],
    )

    state = make_controller().controller.snapshot()

    assert [e.captured_at for e in state.pins] == [0.0]
    assert [e.captured_at for e in state.recents] == [0.0, 0.0]
