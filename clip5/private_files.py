"""Private documents: where a Clip5 file lives, safe JSON reads, atomic owner-only writes.

GTK-free. Every Clip5 file that holds user data goes through here, so file
safety is tested once at this interface.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from collections.abc import Callable, Mapping
from contextlib import suppress
from pathlib import Path

DIRECTORY_MODE = 0o700
FILE_MODE = 0o600


def _home(variable: str, fallback: str, environ: Mapping[str, str] | None) -> Path:
    env = os.environ if environ is None else environ
    configured = env.get(variable, "").strip()
    return Path(configured) if configured else Path.home() / fallback


def xdg_data_home(environ: Mapping[str, str] | None = None) -> Path:
    return _home("XDG_DATA_HOME", ".local/share", environ)


def xdg_config_home(environ: Mapping[str, str] | None = None) -> Path:
    return _home("XDG_CONFIG_HOME", ".config", environ)


def xdg_state_home(environ: Mapping[str, str] | None = None) -> Path:
    return _home("XDG_STATE_HOME", ".local/state", environ)


def read_json_object(
    path: Path, clock: Callable[[], float] = time.time
) -> dict[str, object] | None:
    """Return the JSON object in ``path``, or None when there is no usable document.

    A missing or unreadable file is never renamed. Invalid UTF-8, invalid JSON
    and a non-object top level set the file aside.
    """
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        set_aside(path, clock)
        return None
    except OSError:
        return None
    try:
        document = json.loads(raw)
    except ValueError:
        set_aside(path, clock)
        return None
    if not isinstance(document, dict):
        set_aside(path, clock)
        return None
    return document


def set_aside(path: Path, clock: Callable[[], float] = time.time) -> None:
    """Rename ``path`` to ``<name>.corrupt-<YYYYMMDDTHHMMSS>[-n]``; failure is ignored."""
    stamp = time.strftime("%Y%m%dT%H%M%S", time.localtime(clock()))
    target = path.with_name(f"{path.name}.corrupt-{stamp}")
    counter = 1
    while target.exists():
        target = path.with_name(f"{path.name}.corrupt-{stamp}-{counter}")
        counter += 1
    with suppress(OSError):
        os.replace(path, target)


def write_private_file(path: Path, content: str | bytes, *, own_directory: bool = True) -> None:
    """Atomically write ``content`` to ``path`` with mode 0600.

    A missing directory is created 0700. An existing directory is tightened to
    0700 only when ``own_directory`` (Clip5's own); a failure to tighten is
    ignored. Any other failure is raised and leaves no temporary file behind.
    """
    data = content.encode("utf-8") if isinstance(content, str) else content
    directory = path.parent
    directory.mkdir(mode=DIRECTORY_MODE, parents=True, exist_ok=True)
    if own_directory:
        with suppress(OSError):
            os.chmod(directory, DIRECTORY_MODE)

    descriptor, temp_name = tempfile.mkstemp(dir=directory, prefix=f".{path.name}.", suffix=".tmp")
    temporary = Path(temp_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, FILE_MODE)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
