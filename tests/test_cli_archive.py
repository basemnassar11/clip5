"""Archive search, clear and copy parsing from the command line, with no display."""

from __future__ import annotations

from pathlib import Path

import pytest

from clip5.archive import Archive
from clip5.cli import CommandLineError, parse_arguments
from test_cli import run_cli


def seed(data_home: Path, *records: tuple[str, float]) -> Archive:
    archive = Archive(data_home / "clip5" / "archive.db")
    for text, when in records:
        archive.record(text, when)
    archive.close()
    return archive


def search(data_home: Path, query: str) -> list[str]:
    result = run_cli("--archive-search", query, env={"XDG_DATA_HOME": str(data_home)})
    assert result.returncode == 0, result.stderr
    return result.stdout.splitlines()


def test_search_ignores_case_and_lists_newest_last_seen_first(tmp_path: Path) -> None:
    seed(tmp_path, ("Deploy prod", 100.0), ("unrelated", 200.0), ("redeploy STAGING", 300.0))

    lines = search(tmp_path, "DEPLOY")

    assert len(lines) == 2
    assert "redeploy STAGING" in lines[0]
    assert "Deploy prod" in lines[1]
    assert lines[0].split()[0] == "3"  # the id --archive-copy takes


def test_the_preview_is_one_truncated_line(tmp_path: Path) -> None:
    seed(tmp_path, ("first line\nsecond line" + "x" * 500, 100.0))

    [line] = search(tmp_path, "")

    assert "first line↵second line" in line
    assert line.endswith("…")
    assert len(line) < 140


def test_an_empty_query_lists_the_newest_records(tmp_path: Path) -> None:
    seed(tmp_path, ("a", 1.0), ("b", 2.0))

    assert [line.split()[-1] for line in search(tmp_path, "")] == ["b", "a"]


def test_a_missing_archive_prints_nothing(tmp_path: Path) -> None:
    assert search(tmp_path, "") == []
    assert not (tmp_path / "clip5").exists()


def test_clear_empties_the_archive(tmp_path: Path) -> None:
    seed(tmp_path, ("a", 1.0))

    result = run_cli("--archive-clear", env={"XDG_DATA_HOME": str(tmp_path)})

    assert result.returncode == 0, result.stderr
    assert search(tmp_path, "") == []


def test_help_lists_the_archive_group() -> None:
    result = run_cli("--help")

    assert "archive:" in result.stdout
    for option in ("--archive-search", "--archive-copy", "--archive-clear"):
        assert option in result.stdout


@pytest.mark.parametrize("argv", [["--archive-copy"], ["--archive-copy", "seven"]])
def test_archive_copy_needs_an_integer_id(argv: list[str]) -> None:
    with pytest.raises(CommandLineError) as error:
        parse_arguments(argv)
    assert error.value.status == 2


def test_archive_copy_parses_its_id() -> None:
    assert parse_arguments(["--archive-copy", "7"]).archive_copy == 7
