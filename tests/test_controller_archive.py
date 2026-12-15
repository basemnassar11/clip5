"""The opt-in Archive through the ClipController seam, on a real SQLite file."""

from __future__ import annotations

import stat
from collections.abc import Callable
from pathlib import Path

from clip5.archive import Archive
from clip5.config import Config
from conftest import ControllerHarness

Make = Callable[..., ControllerHarness]
ON = Config(archive_enabled=True)
SECRET = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA0example\n-----END RSA PRIVATE KEY-----"


def records(path: Path) -> list[tuple[str, float, float, int]]:
    return [(r.text, r.first_seen, r.last_seen, r.count) for r in Archive(path).search("")]


def capture(harness: ControllerHarness, *texts: str) -> None:
    for text in texts:
        harness.clock.advance(10)
        harness.monitor.emit(text)


def test_a_capture_is_recorded(make_controller: Make, archive_path: Path) -> None:
    harness = make_controller(config=ON)
    capture(harness, "hello")

    assert records(archive_path) == [("hello", 1010.0, 1010.0, 1)]


def test_a_repeated_capture_updates_last_seen_and_count(make_controller: Make, archive_path: Path) -> None:
    harness = make_controller(config=ON)
    capture(harness, "hello", "other", "hello")

    assert records(archive_path) == [("hello", 1010.0, 1030.0, 2), ("other", 1020.0, 1020.0, 1)]


def test_nothing_is_recorded_while_paused_filtered_or_loop_guarded(
    make_controller: Make, archive_path: Path
) -> None:
    harness = make_controller(config=ON)
    capture(harness, "kept")
    harness.controller.copy_back("kept")
    harness.monitor.emit("kept")  # the Copy-back echo
    capture(harness, SECRET, "   ")
    harness.controller.pause()
    capture(harness, "while paused")

    assert [(t, c) for t, _f, _l, c in records(archive_path)] == [("kept", 1)]


def test_nothing_is_recorded_while_the_archive_is_disabled(make_controller: Make, archive_path: Path) -> None:
    harness = make_controller()
    capture(harness, "hello")

    assert records(archive_path) == []
    assert not archive_path.exists()


def test_the_oldest_last_seen_is_evicted_over_the_cap(make_controller: Make, archive_path: Path) -> None:
    harness = make_controller(config=Config(archive_enabled=True, archive_max_records=3))
    capture(harness, "a", "b", "c", "a", "d")

    assert [r[0] for r in records(archive_path)] == ["d", "a", "c"]


def test_a_lowered_cap_trims_on_start(make_controller: Make, archive_path: Path) -> None:
    harness = make_controller(config=ON)
    capture(harness, "a", "b", "c")
    harness.controller.stop()

    make_controller(config=Config(archive_enabled=True, archive_max_records=1))

    assert [r[0] for r in records(archive_path)] == ["c"]


def test_delete_and_clear_on_the_hud_leave_the_archive(make_controller: Make, archive_path: Path) -> None:
    harness = make_controller(config=ON)
    capture(harness, "a", "b")
    harness.controller.delete("a")
    harness.controller.clear_all()

    assert [r[0] for r in records(archive_path)] == ["b", "a"]


def test_a_corrupt_archive_is_set_aside_and_capture_goes_on(make_controller: Make, archive_path: Path) -> None:
    archive_path.parent.mkdir(mode=0o700, parents=True)
    archive_path.write_bytes(b"not a database at all, just junk" * 100)

    harness = make_controller(config=ON)
    capture(harness, "hello")

    assert [e.text for e in harness.controller.snapshot().recents] == ["hello"]
    assert [r[0] for r in records(archive_path)] == ["hello"]
    assert any(p.name.startswith("archive.db.corrupt-") for p in archive_path.parent.iterdir())


def test_the_archive_file_is_private(make_controller: Make, archive_path: Path) -> None:
    harness = make_controller(config=ON)
    capture(harness, "hello")

    assert stat.S_IMODE(archive_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(archive_path.parent.stat().st_mode) == 0o700


def test_the_log_never_contains_content(make_controller: Make, archive_path: Path) -> None:
    events: list[str] = []
    archive_path.parent.mkdir(mode=0o700, parents=True)
    archive_path.write_bytes(b"junk" * 100)
    harness = make_controller(config=ON, event_log=events.append)
    capture(harness, "hello", SECRET, "hello")

    assert events
    assert not any("hello" in e or "PRIVATE" in e for e in events)


def test_copying_an_archived_record_goes_through_copy_back(make_controller: Make, archive_path: Path) -> None:
    harness = make_controller(config=ON)
    capture(harness, "old value")
    harness.controller.clear_all()
    [record] = Archive(archive_path).search("")

    assert harness.controller.copy_archived(record.id)

    assert harness.clipboard.writes == ["old value"]
    assert harness.controller.snapshot().copied_text == "old value"
    harness.monitor.emit("old value")  # the echo
    assert harness.controller.snapshot().recents == ()
    assert records(archive_path)[0][3] == 1


def test_an_unknown_archive_id_copies_nothing(make_controller: Make) -> None:
    harness = make_controller(config=ON)
    capture(harness, "a")

    assert not harness.controller.copy_archived(999)
    assert harness.clipboard.writes == []


def test_a_repeat_of_a_pin_still_updates_its_record(make_controller: Make, archive_path: Path) -> None:
    harness = make_controller(config=ON)
    capture(harness, "hello")
    harness.controller.pin("hello")
    capture(harness, "hello")

    assert records(archive_path) == [("hello", 1010.0, 1020.0, 2)]


def test_a_failed_archive_copy_reports_failure(make_controller: Make) -> None:
    harness = make_controller(config=ON)
    capture(harness, "a")
    harness.clipboard.fail = True

    assert not harness.controller.copy_archived(1)
