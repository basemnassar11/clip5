"""Versioned JSON history storage.

The store owns the history schema: the version check, the shape of Pins and
Recents, and Entry mapping. File safety lives in ``private_files``. It has no
GTK imports and never logs clipboard content.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from pathlib import Path

from . import constants, private_files
from .capture import is_eligible
from .models import Entry, HistoryData

HISTORY_VERSION = 1
HISTORY_FILENAME = "history.json"
DATA_DIRECTORY = "clip5"


def default_history_path(environ: Mapping[str, str] | None = None) -> Path:
    """Return ``$XDG_DATA_HOME/clip5/history.json`` or the libdir fallback."""
    return private_files.xdg_data_home(environ) / DATA_DIRECTORY / HISTORY_FILENAME


class HistoryStore:
    """Loads and saves Recents and Pins as one versioned JSON document."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = Path(path) if path is not None else default_history_path()

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> HistoryData:
        """Return sanitized history, setting a malformed document aside."""
        document = private_files.read_json_object(self._path)
        if document is None:
            return HistoryData()
        version = document.get("version")
        recents_raw = document.get("recents")
        pins_raw = document.get("pins")
        if (
            isinstance(version, bool)
            or version != HISTORY_VERSION
            or not isinstance(recents_raw, list)
            or not isinstance(pins_raw, list)
        ):
            private_files.set_aside(self._path)
            return HistoryData()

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
        private_files.write_private_file(
            self._path, json.dumps(document, ensure_ascii=False) + "\n"
        )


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
        if not isinstance(text, str) or not is_eligible(text) or text in seen:
            continue
        seen.add(text)
        captured_at = _capture_time(item.get("captured_at"))
        pinned_at = _capture_time(item.get("pinned_at")) if pinned else None
        entries.append(
            Entry(text=text, captured_at=captured_at, pinned_at=pinned_at)
        )
    return entries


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
