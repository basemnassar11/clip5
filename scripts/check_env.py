#!/usr/bin/env python3
"""Read-only GTK3/X11 checks for the Clip5 platform canary."""

from __future__ import annotations

import os
import subprocess
import sys

os.environ["GDK_BACKEND"] = "x11"


def main() -> int:
    failures = 0

    def ok(message: str) -> None:
        print(f"PASS {message}")

    def fail(message: str) -> None:
        nonlocal failures
        failures += 1
        print(f"FAIL {message}")

    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk, Gtk
    except Exception as exc:  # pragma: no cover - import failure is the check
        fail(f"GTK3/Gdk import: {exc}")
        return 1

    ok(f"GTK3 {Gtk.get_major_version()}.{Gtk.get_minor_version()}.{Gtk.get_micro_version()}")

    try:
        from gi.repository import GdkX11  # noqa: F401

        ok("GdkX11 typelib")
    except Exception as exc:  # pragma: no cover - import failure is the check
        fail(f"GdkX11 typelib: {exc}")

    try:
        gi.require_version("AyatanaAppIndicator3", "0.1")
        from gi.repository import AyatanaAppIndicator3  # noqa: F401

        ok("AyatanaAppIndicator3 typelib")
    except Exception as exc:  # pragma: no cover - import failure is the check
        fail(f"AyatanaAppIndicator3 typelib: {exc}")

    try:
        initialized, _ = Gtk.init_check(None)
    except Exception as exc:  # pragma: no cover - display failure is the check
        fail(f"GTK init: {exc}")
        return 1

    if not initialized:
        fail("GTK could not open the X11 display; is XWayland running?")
        return 1

    display = Gdk.Display.get_default()
    if display is None:
        fail("Gdk has no display")
        return 1

    ok(f"display backend {display.__class__.__name__}")
    monitor_count = display.get_n_monitors()
    if monitor_count < 1:
        fail("Gdk reports no monitors")
        return 1

    monitor = display.get_primary_monitor() or display.get_monitor(0)
    if monitor is None:
        fail("Gdk reports no primary monitor")
        return 1

    geometry = monitor.get_geometry()
    workarea = monitor.get_workarea()
    print(
        "INFO monitor="
        f"{monitor.get_model() or 'unknown'} "
        f"geometry={geometry.width}x{geometry.height}+{geometry.x}+{geometry.y} "
        f"workarea={workarea.width}x{workarea.height}+{workarea.x}+{workarea.y} "
        f"scale={monitor.get_scale_factor()}"
    )

    settings = Gtk.Settings.get_default()
    if settings is not None:
        print(
            "INFO theme="
            f"{settings.get_property('gtk-theme-name')} "
            f"dark_preference={bool(settings.get_property('gtk-application-prefer-dark-theme'))}"
        )

    try:
        scheme = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if scheme.returncode == 0:
            print(f"INFO color-scheme={scheme.stdout.strip()}")
    except Exception:
        pass

    if failures:
        print("RESULT: FAIL")
        return 1

    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
