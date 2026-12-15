#!/usr/bin/env python3
"""Bidirectional Mutter XWayland clipboard bridge canary for Clip5."""

from __future__ import annotations

import os
import select
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts" / "x11_clipboard.py"


class LineReader:
    """Read newline-delimited child output without blocking past a deadline."""

    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        if process.stdout is None:
            raise RuntimeError("child has no stdout pipe")
        self.process = process
        self.fd = process.stdout.fileno()
        self.buffer = b""

    def readline(self, deadline: float) -> str | None:
        while b"\n" not in self.buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            ready, _, _ = select.select([self.fd], [], [], remaining)
            if not ready:
                return None
            chunk = os.read(self.fd, 4096)
            if not chunk:
                return None
            self.buffer += chunk

        line, self.buffer = self.buffer.split(b"\n", 1)
        return line.decode("utf-8", "replace").rstrip("\r")


def read_until(reader: LineReader, prefix: str, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        line = reader.readline(deadline)
        if line is None:
            return False
        if line == prefix or line.startswith(prefix):
            return True


def x11_environment() -> dict[str, str]:
    environment = os.environ.copy()
    environment["GDK_BACKEND"] = "x11"
    return environment


def stop(process: subprocess.Popen[bytes] | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=2)


def snapshot_text() -> str | None:
    """Best-effort snapshot of text on the Wayland clipboard."""
    try:
        types = subprocess.run(
            ["wl-paste", "--list-types"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except Exception:
        return None

    if types.returncode != 0 or "text/" not in types.stdout.lower():
        return None

    try:
        text = subprocess.run(
            ["wl-paste", "--no-newline"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except Exception:
        return None

    if text.returncode != 0 or not text.stdout:
        return None
    return text.stdout


def restore_text(text: str | None) -> None:
    if text is None:
        print("INFO no prior text selection restored")
        return

    try:
        result = subprocess.run(
            ["wl-copy"],
            input=text,
            text=True,
            timeout=5,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except Exception as exc:
        print(f"WARN could not restore the prior clipboard text: {exc}")
        return

    if result.returncode == 0:
        print("INFO prior clipboard text restored (content not shown; wl-copy owns it)")
    else:
        print("WARN could not restore the prior clipboard text")


def wayland_to_x11() -> bool:
    token = f"clip5-canary-{uuid.uuid4()}"
    watcher: subprocess.Popen[bytes] | None = None
    copy_process: subprocess.Popen[bytes] | None = None

    try:
        watcher = subprocess.Popen(
            [
                sys.executable,
                str(HELPER),
                "watch",
                "--expect",
                token,
                "--timeout",
                "7",
            ],
            env=x11_environment(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        reader = LineReader(watcher)

        if not read_until(reader, "WATCHER_READY", 5):
            print("FAIL wayland-to-x11: X11 watcher did not become ready")
            return False

        copy_process = subprocess.Popen(
            [
                "wl-copy",
                "--foreground",
                "--type",
                "text/plain;charset=utf-8",
                token,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        time.sleep(0.3)

        if copy_process.poll() is not None:
            print("FAIL wayland-to-x11: wl-copy exited before serving the selection")
            return False

        if not read_until(reader, "TEXT_OK", 6):
            print("FAIL wayland-to-x11: X11 watcher did not observe the Wayland text")
            return False

        print("PASS wayland-to-x11")
        return True
    finally:
        stop(copy_process)
        stop(watcher)


def x11_to_wayland() -> bool:
    token = f"clip5-canary-{uuid.uuid4()}"
    owner: subprocess.Popen[bytes] | None = None

    try:
        owner = subprocess.Popen(
            [
                sys.executable,
                str(HELPER),
                "own",
                "--text",
                token,
                "--hold",
                "8",
            ],
            env=x11_environment(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        reader = LineReader(owner)

        if not read_until(reader, "OWNER_READY", 5):
            print("FAIL x11-to-wayland: X11 owner did not become ready")
            return False

        deadline = time.monotonic() + 6
        last_error = ""
        while time.monotonic() < deadline:
            try:
                paste = subprocess.run(
                    ["wl-paste", "--no-newline"],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    check=False,
                )
            except Exception as exc:
                last_error = str(exc)
                time.sleep(0.2)
                continue

            if paste.returncode == 0 and paste.stdout.strip() == token:
                print("PASS x11-to-wayland")
                return True

            last_error = paste.stderr.strip() or f"exit {paste.returncode}"
            time.sleep(0.2)

        print(f"FAIL x11-to-wayland: wl-paste did not read the X11 text ({last_error})")
        return False
    finally:
        stop(owner)


def main() -> int:
    if not os.environ.get("DISPLAY"):
        print("FAIL DISPLAY is unset; the XWayland side of the bridge is unavailable")
        return 1
    if not os.environ.get("WAYLAND_DISPLAY"):
        print("FAIL WAYLAND_DISPLAY is unset; the Wayland side of the bridge is unavailable")
        return 1
    if not HELPER.is_file():
        print(f"FAIL missing X11 helper: {HELPER}")
        return 1
    for command_name in ("wl-copy", "wl-paste"):
        if shutil.which(command_name) is None:
            print(f"FAIL missing command: {command_name}")
            return 1

    print("INFO the clipboard will be replaced temporarily and restored when possible")
    original = snapshot_text()

    try:
        wayland_ok = wayland_to_x11()
        x11_ok = x11_to_wayland()
    finally:
        restore_text(original)

    if wayland_ok and x11_ok:
        print("RESULT: PASS")
        return 0

    print("RESULT: FAIL")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
