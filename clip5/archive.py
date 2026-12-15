"""The opt-in Archive: one SQLite record per distinct Captured text.

GTK-free and stdlib-only. The running app writes it; the CLI reads and clears
it from another process, so the database uses WAL and a busy timeout. See
ADR 0002. Nothing here logs clipboard content.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from . import private_files

ARCHIVE_FILENAME = "archive.db"
BUSY_TIMEOUT_SECONDS = 5.0
SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY,
    text TEXT NOT NULL UNIQUE,
    first_seen REAL NOT NULL,
    last_seen REAL NOT NULL,
    count INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS records_last_seen ON records (last_seen);
"""


def default_archive_path() -> Path:
    """Return ``$XDG_DATA_HOME/clip5/archive.db``, beside the history file."""
    return private_files.xdg_data_home() / "clip5" / ARCHIVE_FILENAME


@dataclass(frozen=True, slots=True)
class ArchiveRecord:
    id: int
    text: str
    first_seen: float
    last_seen: float
    count: int


class Archive:
    """Records Captures, newest last-seen kept, capped at ``max_records`` when given.

    Reads never create the file. A file that is not a database is set aside and
    replaced when the Archive is opened for writing.
    """

    def __init__(self, path: Path, max_records: int | None = None) -> None:
        self._path = Path(path)
        self._max_records = max_records
        self._connection: sqlite3.Connection | None = None

    def open(self) -> None:
        """Create or repair the file and apply the cap."""
        self._connect(create=True)
        self._trim()

    def record(self, text: str, now: float) -> None:
        connection = self._connect(create=True)
        assert connection is not None  # create=True always connects or raises
        with connection:
            connection.execute(
                "INSERT INTO records (text, first_seen, last_seen, count) VALUES (?, ?, ?, 1) "
                "ON CONFLICT (text) DO UPDATE SET last_seen = excluded.last_seen, count = count + 1",
                (text, now, now),
            )
        self._trim()

    def search(self, query: str) -> list[ArchiveRecord]:
        """Records containing ``query``, ignoring case, newest last-seen first."""
        connection = self._connect(create=False)
        if connection is None:
            return []
        rows = connection.execute(
            "SELECT id, text, first_seen, last_seen, count FROM records "
            "WHERE contains_folded(text, ?) ORDER BY last_seen DESC, id DESC",
            (query.casefold(),),
        )
        return [ArchiveRecord(*row) for row in rows]

    def get(self, record_id: int) -> ArchiveRecord | None:
        connection = self._connect(create=False)
        if connection is None:
            return None
        row = connection.execute(
            "SELECT id, text, first_seen, last_seen, count FROM records WHERE id = ?", (record_id,)
        ).fetchone()
        return None if row is None else ArchiveRecord(*row)

    def clear(self) -> None:
        """Delete every record; secure_delete and a checkpoint keep the text off disk."""
        connection = self._connect(create=False)
        if connection is None:
            return
        with connection:
            connection.execute("DELETE FROM records")
        connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def _trim(self) -> None:
        if self._max_records is None or self._connection is None:
            return
        with self._connection:
            self._connection.execute(
                "DELETE FROM records WHERE id NOT IN "
                "(SELECT id FROM records ORDER BY last_seen DESC, id DESC LIMIT ?)",
                (self._max_records,),
            )

    def _connect(self, *, create: bool) -> sqlite3.Connection | None:
        if self._connection is not None:
            return self._connection
        if not self._path.exists():
            if not create:
                return None
            _create_private_file(self._path)
        try:
            self._connection = _open(self._path)
        except sqlite3.DatabaseError:
            if not create:
                raise
            private_files.set_aside(self._path)
            for suffix in ("-wal", "-shm"):
                with suppress(OSError):
                    os.unlink(f"{self._path}{suffix}")
            _create_private_file(self._path)
            self._connection = _open(self._path)
        return self._connection


def _create_private_file(path: Path) -> None:
    path.parent.mkdir(mode=private_files.DIRECTORY_MODE, parents=True, exist_ok=True)
    with suppress(OSError):
        os.chmod(path.parent, private_files.DIRECTORY_MODE)
    os.close(os.open(path, os.O_CREAT | os.O_WRONLY, private_files.FILE_MODE))
    os.chmod(path, private_files.FILE_MODE)


def _open(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path, timeout=BUSY_TIMEOUT_SECONDS)
    try:
        connection.create_function(
            "contains_folded", 2, lambda text, query: query in text.casefold(), deterministic=True
        )
        connection.execute("PRAGMA secure_delete = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(SCHEMA)
    except sqlite3.DatabaseError:
        connection.close()
        raise
    return connection
