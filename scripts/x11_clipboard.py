#!/usr/bin/env python3
"""X11 clipboard helper for the Clip5 bridge canary.

The helper deliberately forces the X11 GDK backend. It is not imported by the
application; it only exists to prove the Mutter XWayland clipboard bridge.
"""

from __future__ import annotations

import argparse
import os
import sys

os.environ["GDK_BACKEND"] = "x11"

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")

from gi.repository import Gdk, GLib, Gtk


def initialize() -> None:
    initialized, _ = Gtk.init_check(None)
    if not initialized:
        print("GTK_INIT_FAILED", file=sys.stderr, flush=True)
        raise SystemExit(1)


def watch(expected: str, timeout: float) -> int:
    initialize()
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    timed_out = False

    def on_timeout() -> bool:
        nonlocal timed_out
        timed_out = True
        print("TIMEOUT", flush=True)
        Gtk.main_quit()
        return False

    def on_text(_clipboard: Gtk.Clipboard, text: str | None, _data: object) -> None:
        if text == expected:
            print("TEXT_OK", flush=True)
            Gtk.main_quit()
        else:
            print("IGNORED", flush=True)

    def request_text() -> bool:
        clipboard.request_text(on_text, None)
        return False

    def on_owner_change(clipboard: Gtk.Clipboard, _event: Gdk.EventOwnerChange) -> None:
        # The Mutter bridge can take a moment to serve the new owner. Retry a
        # few times instead of assuming the first request wins the race.
        for delay_ms in (0, 100, 300):
            GLib.timeout_add(delay_ms, request_text)

    clipboard.connect("owner-change", on_owner_change)
    GLib.timeout_add(int(timeout * 1000), on_timeout)
    print("WATCHER_READY", flush=True)
    Gtk.main()
    return 0 if not timed_out else 1


def own(text: str, hold: float) -> int:
    initialize()
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)

    def on_timeout() -> bool:
        Gtk.main_quit()
        return False

    clipboard.set_text(text, -1)
    GLib.timeout_add(int(hold * 1000), on_timeout)
    print("OWNER_READY", flush=True)
    Gtk.main()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="X11 clipboard helper for the Clip5 canary")
    subparsers = parser.add_subparsers(dest="mode", required=True)

    watcher = subparsers.add_parser("watch", help="watch for an expected clipboard text")
    watcher.add_argument("--expect", required=True)
    watcher.add_argument("--timeout", type=float, default=6.0)

    owner = subparsers.add_parser("own", help="own the X11 clipboard for a fixed time")
    owner.add_argument("--text", required=True)
    owner.add_argument("--hold", type=float, default=6.0)

    args = parser.parse_args()
    if args.mode == "watch":
        return watch(args.expect, args.timeout)
    return own(args.text, args.hold)


if __name__ == "__main__":
    raise SystemExit(main())
