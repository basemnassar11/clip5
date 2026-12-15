"""Private, truncated, content-free logging for Clip5.

The log is a diagnostic aid, never a record of what the user copied. Records
carry an event name and, at most, a short fixed detail; every field is
flattened to one printable line so clipboard text cannot be smuggled into the
file as a value. Log failures are swallowed: a missing state directory must
never break the HUD.
"""

from __future__ import annotations

import os
import time
from collections.abc import Mapping
from pathlib import Path

from . import constants


def default_log_path(environ: Mapping[str, str] | None = None) -> Path:
    """Return ``$XDG_STATE_HOME/clip5/clip5.log`` with a local-state fallback."""
    env = os.environ if environ is None else environ
    state_home = env.get("XDG_STATE_HOME", "").strip()
    root = Path(state_home) if state_home else Path.home() / ".local" / "state"
    return root / constants.LOG_DIRECTORY / constants.LOG_FILENAME


def content_free(value: object) -> str:
    """Flatten one field into a short, single-line, printable string."""
    flattened = "".join(
        character if character.isprintable() else " " for character in str(value)
    )
    return " ".join(flattened.split())[: constants.LOG_FIELD_MAX_CHARS]


class ApplicationLog:
    """Appends content-free records, rotating when the size cap is reached."""

    def __init__(
        self,
        path: Path | str | None = None,
        max_bytes: int = constants.LOG_MAX_BYTES,
    ) -> None:
        self._path = Path(path) if path is not None else default_log_path()
        self._max_bytes = max(1024, int(max_bytes))

    @property
    def path(self) -> Path:
        return self._path

    def info(self, event: str, detail: str | None = None) -> None:
        self._write("INFO", event, detail)

    def warning(self, event: str, detail: str | None = None) -> None:
        self._write("WARNING", event, detail)

    def error(self, event: str, detail: str | None = None) -> None:
        self._write("ERROR", event, detail)

    def _write(self, level: str, event: str, detail: str | None) -> None:
        message = content_free(event)
        if not message:
            return
        fields = [
            time.strftime("%Y-%m-%dT%H:%M:%S"),
            f"clip5[{os.getpid()}]",
            level,
            message,
        ]
        if detail is not None:
            flattened = content_free(detail)
            if flattened:
                fields.append(flattened)
        line = (" ".join(fields) + "\n").encode("utf-8")
        try:
            self._prepare_directory()
            if self._size() + len(line) > self._max_bytes:
                self._rotate()
            descriptor = os.open(
                self._path,
                os.O_WRONLY | os.O_APPEND | os.O_CREAT,
                constants.LOG_FILE_MODE,
            )
            try:
                os.fchmod(descriptor, constants.LOG_FILE_MODE)
                os.write(descriptor, line)
            finally:
                os.close(descriptor)
        except OSError:
            return

    def _prepare_directory(self) -> None:
        directory = self._path.parent
        directory.mkdir(mode=constants.LOG_DIRECTORY_MODE, parents=True, exist_ok=True)
        os.chmod(directory, constants.LOG_DIRECTORY_MODE)

    def _size(self) -> int:
        try:
            return self._path.stat().st_size
        except OSError:
            return 0

    def _rotate(self) -> None:
        rotated = self._path.with_name(f"{self._path.name}.1")
        os.replace(self._path, rotated)
        os.chmod(rotated, constants.LOG_FILE_MODE)


def create_log(path: Path | str | None = None) -> ApplicationLog:
    """Return the application log; constructing one never raises."""
    return ApplicationLog(path)
