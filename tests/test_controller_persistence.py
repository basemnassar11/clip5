"""Restart persistence and corrupt-history recovery through the ClipController seam."""

from __future__ import annotations

import json
import stat
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from clip5 import constants
from clip5.models import HUDState
from clip5.storage import HistoryStore
from conftest import ControllerHarness

ENTRY_LIMIT_BYTES = 64 * 1024


def recents_text(harness: ControllerHarness) -> list[str]:
    return [entry.text for entry in harness.controller.snapshot().recents]


def write_history(path: Path, document: object) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding="utf-8")


def read_history(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def entry(text: object, captured_at: object = 0) -> dict[str, object]:
    return {"text": text, "captured_at": captured_at}


def test_clean_quit_restores_five_newest_recents_after_restart(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    first = make_controller()
    for number in range(6):
        first.monitor.emit(f"entry {number}")
        first.clock.advance(1.0)

    first.controller.stop()

    restarted = make_controller(history_store=HistoryStore(history_path))

    state = restarted.controller.snapshot()
    assert [item.text for item in state.recents] == [
        "entry 5",
        "entry 4",
        "entry 3",
        "entry 2",
        "entry 1",
    ]
    assert [item.captured_at for item in state.recents] == [
        1_005.0,
        1_004.0,
        1_003.0,
        1_002.0,
        1_001.0,
    ]


def test_start_notifies_subscribers_with_restored_recents(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    first = make_controller()
    first.monitor.emit("journalctl -xe")
    first.controller.stop()

    restarted = make_controller(history_store=HistoryStore(history_path))

    assert restarted.states
    assert restarted.states[0] == restarted.controller.snapshot()
    assert [item.text for item in restarted.states[0].recents] == ["journalctl -xe"]


def test_round_trip_restores_text_verbatim_and_keeps_capture_time(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    payload = '  printf \'%s\\n\' "$HOME"\n\n\tsecond line  '
    first = make_controller()
    first.monitor.emit(payload)
    captured_at = first.controller.snapshot().recents[0].captured_at

    first.controller.stop()
    restarted = make_controller(history_store=HistoryStore(history_path))

    (restored,) = restarted.controller.snapshot().recents
    assert restored.text == payload
    assert restored.captured_at == captured_at


def test_corrupt_history_is_set_aside_and_the_app_starts_empty(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    history_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    history_path.write_text("{not valid json", encoding="utf-8")

    harness = make_controller()

    assert harness.controller.snapshot().recents == ()
    quarantined = sorted(history_path.parent.glob("history.json.corrupt-*"))
    assert len(quarantined) == 1
    assert quarantined[0].read_text(encoding="utf-8") == "{not valid json"
    assert not history_path.exists()

    harness.monitor.emit("fresh start")
    harness.controller.stop()

    assert [item["text"] for item in read_history(history_path)["recents"]] == ["fresh start"]


@pytest.mark.parametrize(
    "content",
    [
        "",
        "null",
        "[]",
        '"text"',
        '{"version": 2, "pins": [], "recents": []}',
        '{"version": 1, "pins": []}',
        '{"version": 1, "recents": []}',
        '{"version": 1, "pins": {}, "recents": []}',
        '{"version": 1, "pins": [], "recents": {}}',
    ],
)
def test_malformed_history_is_quarantined(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
    content: str,
) -> None:
    history_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    history_path.write_text(content, encoding="utf-8")

    harness = make_controller()

    assert harness.controller.snapshot().recents == ()
    assert not history_path.exists()
    assert len(list(history_path.parent.glob("history.json.corrupt-*"))) == 1


def test_load_sanitizes_recents_and_pins(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    oversized = "x" * (ENTRY_LIMIT_BYTES + 1)
    write_history(
        history_path,
        {
            "version": 1,
            "pins": [
                entry("pin-one", 1),
                entry("pin-one", 2),
                entry("   ", 3),
                entry(99, 4),
                entry("pin\x00two", 5),
                entry("pin-two", "bad time"),
                entry("pin-three", 6),
                entry("pin-four", 7),
                entry("pin-five", 8),
                entry("pin-six", 9),
            ],
            "recents": [
                entry("recent-one", 10),
                entry("recent-one", 11),
                entry("", 12),
                entry(" \t\n", 13),
                entry("nul\x00inside", 14),
                entry(oversized, 15),
                entry(123, 16),
                "not a mapping",
                {"captured_at": 17},
                entry("pin-one", 18),
                entry("bad-time", "later"),
                {"text": "missing-time"},
                entry("recent-two", 19),
                entry("recent-three", 20),
                entry("recent-four", 21),
                entry("recent-five", 22),
                entry("recent-six", 23),
            ],
        },
    )

    harness = make_controller()

    state = harness.controller.snapshot()
    assert [item.text for item in state.recents] == [
        "recent-one",
        "bad-time",
        "missing-time",
        "recent-two",
        "recent-three",
    ]
    assert [item.captured_at for item in state.recents] == [10.0, 0.0, 0.0, 19.0, 20.0]

    harness.monitor.emit("fresh")
    harness.controller.flush()

    document = read_history(history_path)
    assert document["version"] == 1
    assert [item["text"] for item in document["pins"]] == [
        "pin-one",
        "pin-two",
        "pin-three",
        "pin-four",
        "pin-five",
    ]
    assert [item["captured_at"] for item in document["pins"]] == [1.0, 0.0, 6.0, 7.0, 8.0]
    assert [item["text"] for item in document["recents"]] == [
        "fresh",
        "recent-one",
        "bad-time",
        "missing-time",
        "recent-two",
    ]


def test_load_accepts_the_entry_limit_exactly_and_drops_one_byte_more(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    exact = "e" * ENTRY_LIMIT_BYTES
    oversized = "o" * (ENTRY_LIMIT_BYTES + 1)
    write_history(
        history_path,
        {"version": 1, "pins": [], "recents": [entry(oversized, 1), entry(exact, 2)]},
    )

    harness = make_controller()

    assert recents_text(harness) == [exact]


def test_clean_shutdown_without_changes_writes_no_history(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()

    harness.controller.stop()

    assert not history_path.exists()


def test_captures_are_saved_after_the_debounce_window(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()

    harness.monitor.emit("first")
    harness.monitor.emit("second")

    assert not history_path.exists()
    assert harness.scheduler.delays
    assert all(
        delay == pytest.approx(constants.SAVE_DEBOUNCE_SECONDS)
        for delay in harness.scheduler.delays
    )
    assert constants.SAVE_DEBOUNCE_SECONDS == pytest.approx(0.25, abs=0.01)

    harness.scheduler.advance(constants.SAVE_DEBOUNCE_SECONDS - 0.01)
    assert not history_path.exists()

    harness.scheduler.advance(0.02)

    document = read_history(history_path)
    assert document["version"] == 1
    assert document["pins"] == []
    assert [item["text"] for item in document["recents"]] == ["second", "first"]
    assert all(set(item) == {"text", "captured_at"} for item in document["recents"])


def test_flush_saves_pending_history_immediately(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()
    harness.monitor.emit("flush me")

    harness.controller.flush()

    assert [item["text"] for item in read_history(history_path)["recents"]] == ["flush me"]


def test_stop_flushes_pending_history(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()
    harness.monitor.emit("stop me")

    harness.controller.stop()

    assert [item["text"] for item in read_history(history_path)["recents"]] == ["stop me"]


def test_history_file_and_directory_are_private(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()
    harness.monitor.emit("private text")
    harness.controller.stop()

    assert stat.S_IMODE(history_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(history_path.parent.stat().st_mode) == 0o700
    assert sorted(path.name for path in history_path.parent.iterdir()) == ["history.json"]


def test_default_history_path_uses_xdg_data_home(
    make_controller: Callable[..., ControllerHarness],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    harness = make_controller(history_store=HistoryStore())

    harness.monitor.emit("xdg entry")
    harness.controller.stop()

    assert (tmp_path / "data" / "clip5" / "history.json").is_file()


def test_default_history_path_falls_back_to_home(
    make_controller: Callable[..., ControllerHarness],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    harness = make_controller(history_store=HistoryStore())

    harness.monitor.emit("home entry")
    harness.controller.stop()

    assert (tmp_path / "home" / ".local" / "share" / "clip5" / "history.json").is_file()


def test_restored_entries_are_still_promoted_by_deduplication(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    first = make_controller()
    for text in ("alpha", "beta"):
        first.monitor.emit(text)
        first.clock.advance(1.0)
    first.controller.stop()

    restarted = make_controller(history_store=HistoryStore(history_path))
    restarted.monitor.emit("alpha")

    state = restarted.controller.snapshot()
    assert [item.text for item in state.recents] == ["alpha", "beta"]
    assert state.count == 2


def test_copy_back_confirmation_still_works_with_persistence(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()
    harness.monitor.emit("docker compose up")
    harness.states.clear()

    harness.controller.copy_back("docker compose up")

    assert harness.clipboard.writes == ["docker compose up"]
    assert harness.controller.snapshot().copied_text == "docker compose up"
    assert harness.states[-1].copied_text == "docker compose up"
