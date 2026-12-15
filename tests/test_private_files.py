"""Private documents module: XDG paths, safe JSON reads, atomic owner-only writes."""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path

import pytest

from clip5 import private_files
from clip5.models import Entry
from clip5.storage import HistoryStore


@pytest.mark.parametrize(
    ("resolve", "variable", "fallback"),
    [
        (private_files.xdg_data_home, "XDG_DATA_HOME", ".local/share"),
        (private_files.xdg_config_home, "XDG_CONFIG_HOME", ".config"),
        (private_files.xdg_state_home, "XDG_STATE_HOME", ".local/state"),
    ],
)
def test_xdg_homes_follow_the_variable_and_fall_back_to_home(
    resolve, variable: str, fallback: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv(variable, str(tmp_path / "custom"))
    assert resolve() == tmp_path / "custom"

    monkeypatch.setenv(variable, "  ")
    assert resolve() == tmp_path / "home" / fallback

    monkeypatch.delenv(variable)
    assert resolve() == tmp_path / "home" / fallback
    assert resolve({variable: "/elsewhere"}) == Path("/elsewhere")


def corrupt_files(path: Path) -> list[Path]:
    return sorted(path.parent.glob(f"{path.name}.corrupt-*"))


def test_a_missing_file_reads_as_no_document(tmp_path: Path) -> None:
    assert private_files.read_json_object(tmp_path / "doc.json") is None
    assert list(tmp_path.iterdir()) == []


def test_a_json_object_is_returned(tmp_path: Path) -> None:
    path = tmp_path / "doc.json"
    path.write_text('{"a": 1}', encoding="utf-8")
    assert private_files.read_json_object(path) == {"a": 1}
    assert path.exists()


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores file permissions")
def test_an_unreadable_file_reads_as_no_document_and_is_not_renamed(tmp_path: Path) -> None:
    path = tmp_path / "doc.json"
    path.write_text("{}", encoding="utf-8")
    path.chmod(0)

    assert private_files.read_json_object(path) is None
    assert path.exists()
    assert corrupt_files(path) == []


@pytest.mark.parametrize(
    "content",
    [b"\xff\xfe\x00bad", b"{not json", b"", b"null", b"[]", b'"text"', b"3"],
    ids=["bad-utf8", "bad-json", "empty", "null", "list", "string", "number"],
)
def test_a_corrupt_file_is_set_aside_and_reads_as_no_document(
    tmp_path: Path, content: bytes
) -> None:
    path = tmp_path / "doc.json"
    path.write_bytes(content)

    assert private_files.read_json_object(path) is None

    assert not path.exists()
    (aside,) = corrupt_files(path)
    assert re.fullmatch(r"doc\.json\.corrupt-\d{8}T\d{6}", aside.name)
    assert aside.read_bytes() == content


def test_set_aside_names_collisions_with_a_counter(tmp_path: Path) -> None:
    path = tmp_path / "doc.json"
    names = []
    for text in ("one", "two", "three"):
        path.write_text(text, encoding="utf-8")
        private_files.set_aside(path, clock=lambda: 1_700_000_000.0)
        assert not path.exists()
    names = [item.name for item in corrupt_files(path)]
    assert len(names) == 3
    base = min(names, key=len)
    assert sorted(names) == sorted([base, f"{base}-1", f"{base}-2"])
    assert (tmp_path / base).read_text(encoding="utf-8") == "one"
    assert (tmp_path / f"{base}-2").read_text(encoding="utf-8") == "three"


def test_write_creates_a_private_file_in_a_private_directory(tmp_path: Path) -> None:
    path = tmp_path / "clip5" / "doc.json"

    private_files.write_private_file(path, '{"a": "é"}\n')

    assert path.read_text(encoding="utf-8") == '{"a": "é"}\n'
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert [item.name for item in path.parent.iterdir()] == ["doc.json"]


def test_write_replaces_an_existing_file_and_tightens_its_mode(tmp_path: Path) -> None:
    path = tmp_path / "doc.json"
    path.write_text("old", encoding="utf-8")
    path.chmod(0o644)

    private_files.write_private_file(path, "new")

    assert path.read_text(encoding="utf-8") == "new"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_write_tightens_an_existing_own_directory(tmp_path: Path) -> None:
    directory = tmp_path / "clip5"
    directory.mkdir(mode=0o755)
    directory.chmod(0o755)

    private_files.write_private_file(directory / "doc.json", "x")

    assert stat.S_IMODE(directory.stat().st_mode) == 0o700


def test_write_keeps_the_mode_of_a_directory_clip5_does_not_own(tmp_path: Path) -> None:
    directory = tmp_path / "autostart"
    directory.mkdir()
    directory.chmod(0o755)

    private_files.write_private_file(directory / "x.desktop", "x", own_directory=False)

    assert stat.S_IMODE(directory.stat().st_mode) == 0o755
    assert stat.S_IMODE((directory / "x.desktop").stat().st_mode) == 0o600


def test_a_missing_directory_that_clip5_does_not_own_is_created_private(tmp_path: Path) -> None:
    path = tmp_path / "autostart" / "x.desktop"

    private_files.write_private_file(path, "x", own_directory=False)

    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory permissions")
def test_a_failed_write_raises_and_leaves_no_temporary_file(tmp_path: Path) -> None:
    directory = tmp_path / "clip5"
    directory.mkdir()
    directory.chmod(0o500)
    try:
        with pytest.raises(OSError):
            private_files.write_private_file(directory / "doc.json", "x", own_directory=False)
    finally:
        directory.chmod(0o700)
    assert list(directory.iterdir()) == []


def test_a_failed_rename_raises_and_cleans_up_the_temporary_file(tmp_path: Path) -> None:
    target = tmp_path / "doc.json"
    target.mkdir()  # replacing a directory with a file fails after the temp file exists

    with pytest.raises(OSError):
        private_files.write_private_file(target, "x")

    assert [item.name for item in tmp_path.iterdir()] == ["doc.json"]
    assert target.is_dir()


def test_the_history_store_lives_in_a_private_file_under_the_xdg_data_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    store = HistoryStore()

    store.save([Entry(text="private", captured_at=1.0)])

    path = tmp_path / "data" / "clip5" / "history.json"
    assert store.path == path
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert [item.name for item in path.parent.iterdir()] == ["history.json"]
