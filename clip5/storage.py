"""Versioned JSON history storage.

The store owns the history file: load-time sanitization, atomic writes with
private modes, and quarantine of corrupt or malformed documents. It has no GTK
imports and never logs clipboard content.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
import time
from collections.abc import Iterable, Mapping
from pathlib import Path

from . import constants
from .models import Entry, HistoryData

HISTORY_VERSION = 1
HISTORY_FILENAME = "history.json"
DATA_DIRECTORY = "clip5"


def default_history_path(environ: Mapping[str, str] | None = None) -> Path:
    """Return ``$XDG_DATA_HOME/clip5/history.json`` or the libdir fallback."""
    env = os.environ if environ is None else environ
    data_home = env.get("XDG_DATA_HOME", "").strip()
    root = Path(data_home) if data_home else Path.home() / ".local" / "share"
    return root / DATA_DIRECTORY / HISTORY_FILENAME


class HistoryStore:
    """Loads and saves Recents and Pins as one versioned JSON document."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = Path(path) if path is not None else default_history_path()

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> HistoryData:
        """Return sanitized history, quarantining a corrupt document.

        A missing file is an empty history. An unreadable file is treated as
        empty so a permissions problem cannot crash startup; it is not renamed
        because the content cannot be inspected.
        """
        try:
            raw = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return HistoryData()
        except UnicodeDecodeError:
            return self._quarantine()
        except OSError:
            return HistoryData()

        try:
            document = json.loads(raw)
        except ValueError:
            return self._quarantine()

        if not isinstance(document, dict):
            return self._quarantine()
        version = document.get("version")
        if isinstance(version, bool) or version != HISTORY_VERSION:
            return self._quarantine()
        recents_raw = document.get("recents")
        pins_raw = document.get("pins")
        if not isinstance(recents_raw, list) or not isinstance(pins_raw, list):
            return self._quarantine()

        pins = _sanitize(pins_raw, constants.PINS_CAPACITY, pinned=True)
        pinned_text = {entry.text for entry in pins}
        recents = _sanitize(recents_raw, constants.RECENTS_CAPACITY, excluded=pinned_text)
        return HistoryData(recents=tuple(recents), pins=tuple(pins))

    def save(self, recents: Iterable[Entry], pins: Iterable[Entry] = ()) -> None:
        """Atomically replace the history file with Recents and Pins."""
        document = {
            "version": HISTORY_VERSION,
            "pins": [_entry_document(entry) for entry in pins],
            "recents": [_entry_document(entry) for entry in recents],
        }
        payload = json.dumps(document, ensure_ascii=False) + "\n"

        directory = self._path.parent
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(directory, 0o700)

        descriptor, temp_name = tempfile.mkstemp(
            dir=directory,
            prefix=f".{self._path.name}.",
            suffix=".tmp",
        )
        temp_path = Path(temp_name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temp_path, 0o600)
            os.replace(temp_path, self._path)
        finally:
            temp_path.unlink(missing_ok=True)

    def _quarantine(self) -> HistoryData:
        stamp = time.strftime("%Y%m%dT%H%M%S", time.localtime())
        target = self._path.with_name(f"{self._path.name}.corrupt-{stamp}")
        suffix = 1
        while target.exists():
            target = self._path.with_name(f"{self._path.name}.corrupt-{stamp}-{suffix}")
            suffix += 1
        try:
            os.replace(self._path, target)
        except OSError:
            return HistoryData()
        return HistoryData()


def _sanitize(
    items: Iterable[object],
    capacity: int,
    excluded: set[str] | None = None,
    pinned: bool = False,
) -> list[Entry]:
    entries: list[Entry] = []
    seen = set(excluded or ())
    for item in items:
        if len(entries) >= capacity:
            break
        if not isinstance(item, dict):
            continue
        text = item.get("text")
        if not isinstance(text, str) or not _valid_text(text) or text in seen:
            continue
        seen.add(text)
        captured_at = _capture_time(item.get("captured_at"))
        pinned_at = _capture_time(item.get("pinned_at")) if pinned else None
        entries.append(
            Entry(text=text, captured_at=captured_at, pinned_at=pinned_at)
        )
    return entries


def _valid_text(text: str) -> bool:
    if not text or not text.strip() or "\x00" in text:
        return False
    try:
        encoded = text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return len(encoded) <= constants.MAX_ENTRY_BYTES


def _capture_time(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    number = float(value)
    if not math.isfinite(number):
        return 0.0
    return number


def _entry_document(entry: Entry) -> dict[str, object]:
    document: dict[str, object] = {
        "text": entry.text,
        "captured_at": entry.captured_at,
    }
    if entry.pinned_at is not None:
        document["pinned_at"] = entry.pinned_at
    return document
