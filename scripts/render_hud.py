#!/usr/bin/env python3
"""See the HUD without a desktop: render its states offscreen to PNG.

    python3 scripts/render_hud.py OUTDIR                  # every state, both schemes
    python3 scripts/render_hud.py OUTDIR --states stress --scheme dark --dump
    python3 scripts/render_hud.py OUTDIR --text-scale 1.25   # GNOME Large Text
    python3 scripts/render_hud.py --tab-order                # needs an X11 display

The stylesheet goes on the screen, as the app's ThemeController does, with the
desktop's monospace font. Hover, focus rings and animation never render
offscreen: check those in the running app. --tab-order uses a real window,
because an offscreen one never moves keyboard focus.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")

from gi.repository import Gio, GLib, Gtk, Pango  # noqa: E402

from clip5 import theme_css  # noqa: E402
from clip5.hud import HudView  # noqa: E402
from clip5.models import Entry, HUDState  # noqa: E402

WIDTH = 380
PILL_WIDTH = 96


def _entries(*texts: str) -> tuple[Entry, ...]:
    return tuple(Entry(text, 0.0) for text in texts)


PINS = _entries(
    "kubectl get pods -n payments --watch",
    "ssh deploy@10.4.2.17 -p 2222",
    "export AWS_PROFILE=staging-readonly",
    "~/work/infra/terraform/envs/prod/eu-west-1",
)
RECENTS = _entries(
    "git rebase -i origin/main --autosquash",
    "a3f9c1e2-7b44-4e0a-9d1c-5f2e8b6a0c31",
    "SELECT id, status, attempts FROM jobs WHERE status = 'failed' ORDER BY created_at DESC LIMIT 20;",
    "docker compose logs -f --tail=200 api",
)
# Edge cases: blank edges, indentation, RTL, CJK, emoji, one character, no
# spaces, tabs, 64 KB, a long URL, and a first line that wraps.
STRESS_PINS = _entries(
    "\n\n\n    def main():\n        return 0",
    "مرحبا بالعالم — نسخ هذا النص",
    "剪贴板历史记录 クリップボード 클립보드 测试",
    "🎉👩‍👩‍👧‍👦🔥 emoji ✅",
    "x",
)
STRESS_RECENTS = _entries(
    "a" * 500,
    "\t\tindented\twith\ttabs",
    "lorem ipsum dolor sit amet " * 2400,
    "https://example.com/" + "path/" * 80,
    "a long first line that certainly wraps past the edge of the row\nsecond",
)

STATES = {
    "full": HUDState(pins=PINS, recents=RECENTS, copied_text=PINS[2].text, visible=True),
    "empty": HUDState(visible=True),
    "paused": HUDState(
        pins=PINS + _entries("make release VERSION=0.3.0"),
        recents=RECENTS,
        paused=True,
        notice="Pin limit reached",
        pin_limit_reached=True,
        visible=True,
    ),
    "pill": HUDState(pins=PINS, recents=RECENTS, collapsed=True, visible=True),
    "stress": HUDState(
        pins=STRESS_PINS,
        recents=STRESS_RECENTS,
        pin_limit_reached=True,
        notice="Copy failed, click the Entry to try again",
        visible=True,
    ),
    "limits-1": HUDState(
        pins=PINS[:1], recents=RECENTS[:1], recents_capacity=1, pin_limit=1,
        pin_limit_reached=True, visible=True,
    ),
    "limits-20": HUDState(
        pins=_entries(*(f"pin {n}" for n in range(20))),
        recents=_entries(*(f"recent {n}" for n in range(12))),
        recents_capacity=20, pin_limit=20, pin_limit_reached=True, visible=True,
    ),
}


def desktop_mono() -> str:
    """The family ThemeController would use, or "" when GNOME settings are absent."""
    try:
        name = Gio.Settings.new("org.gnome.desktop.interface").get_string("monospace-font-name")
    except GLib.Error:
        return ""
    return Pango.FontDescription.from_string(name).get_family() or ""


def settle() -> None:
    for _ in range(50):
        while Gtk.events_pending():
            Gtk.main_iteration()


def dump(widget: Gtk.Widget, depth: int = 0) -> None:
    """Print each widget's classes and allocation: x, y, width, height."""
    box = widget.get_allocation()
    classes = " ".join(widget.get_style_context().list_classes())
    text = f" {widget.get_text()[:40]!r}" if isinstance(widget, Gtk.Label) else ""
    print(f"{'  ' * depth}{type(widget).__name__} [{classes}] {box.x},{box.y} {box.width}x{box.height}{text}")
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            dump(child, depth + 1)


def render(name: str, state: HUDState, outdir: str, scheme: str, show_tree: bool) -> None:
    window = Gtk.OffscreenWindow()
    window.get_style_context().add_class("clip5-hud")
    view = HudView(object())
    surface = Gtk.EventBox()
    surface.get_style_context().add_class("clip5-surface")
    surface.add(view)
    window.add(surface)
    width = PILL_WIDTH if state.collapsed else WIDTH
    window.set_size_request(width, -1)
    view.render(state)
    window.show_all()
    view.render(state)  # show_all() reveals what render() hid; render once more
    if not state.collapsed:
        _minimum, natural = view.get_preferred_height_for_width(WIDTH)
        window.set_size_request(WIDTH, natural)
    settle()
    pixbuf = window.get_pixbuf()
    target = os.path.join(outdir, f"{scheme}-{name}.png")
    pixbuf.savev(target, "png", [], [])
    print(f"{target} {pixbuf.get_width()}x{pixbuf.get_height()}")
    if show_tree:
        dump(view)
    window.destroy()


def tab_order(stops: int = 12) -> None:
    """Print where each Tab press lands, by accessible name."""
    window = Gtk.Window()
    window.move(-2000, -2000)
    view = HudView(object())
    window.add(view)
    view.render(HUDState(pins=PINS[:1], recents=RECENTS[:1], visible=True))
    window.show_all()
    settle()
    for _ in range(stops):
        window.emit("move-focus", Gtk.DirectionType.TAB_FORWARD)
        focus = window.get_focus()
        print(f"{type(focus).__name__}: {focus.get_accessible().get_name()}" if focus else "(none)")
    window.destroy()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("outdir", nargs="?", help="where the PNGs go")
    parser.add_argument("--scheme", choices=("dark", "light", "both"), default="both")
    parser.add_argument("--states", default="full,empty,paused,pill", help=f"comma list of {', '.join(STATES)}")
    parser.add_argument("--text-scale", type=float, default=1.0, help="GNOME text-scaling-factor, e.g. 1.25")
    parser.add_argument("--mono", default=None, help="Entry font family (default: the desktop's)")
    parser.add_argument("--dump", action="store_true", help="print the widget tree with allocations")
    parser.add_argument("--tab-order", action="store_true", help="print the keyboard Tab order and exit")
    args = parser.parse_args()

    if args.tab_order:
        tab_order()
        return 0
    if not args.outdir:
        parser.error("OUTDIR is required unless --tab-order")
    names = args.states.split(",")
    unknown = [name for name in names if name not in STATES]
    if unknown:
        parser.error(f"unknown states: {', '.join(unknown)}")
    os.makedirs(args.outdir, exist_ok=True)
    Gtk.Settings.get_default().set_property("gtk-xft-dpi", int(96 * args.text_scale * 1024))
    mono = desktop_mono() if args.mono is None else args.mono
    schemes = ("dark", "light") if args.scheme == "both" else (args.scheme,)
    screen = Gtk.OffscreenWindow().get_screen()
    for scheme in schemes:
        provider = Gtk.CssProvider()
        palette = theme_css.DARK if scheme == "dark" else theme_css.LIGHT
        provider.load_from_data(theme_css.stylesheet(palette, mono))
        Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        for name in names:
            render(name, STATES[name], args.outdir, scheme, args.dump)
        Gtk.StyleContext.remove_provider_for_screen(screen, provider)
    return 0


if __name__ == "__main__":
    sys.exit(main())
