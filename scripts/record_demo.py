#!/usr/bin/env python3
"""Re-record the README demo from the real app, on a throwaway instance.

    python3 scripts/record_demo.py [OUTDIR]    # default OUTDIR: ~/Videos

Plays a fixed timeline: four Captures, a Pin, a Copy-back, one more Capture.
Writes OUTDIR/clip5-demo.mp4 (1080x1350, for LinkedIn) and docs/demo.gif (for
the README). Quit your own Clip5 first; your clipboard ends up holding the last
demo copy. Needs a GNOME Wayland session with XWayland.

Gotchas this script already works around:
- ffmpeg x11grab records black: XWayland's root window holds no pixels, so
  frames come from the HUD's own GdkWindow, in process.
- Copies go through a non-blocking wl-copy. A blocking clipboard tool inside
  the app's process starves the main loop and the Capture never happens.
- python3-gi-cairo is not installed here, so Gtk.Widget.draw() is unusable.
- GitHub strips <video> pointing at repo files, so the README gets a GIF.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
work = Path(tempfile.mkdtemp(prefix="clip5-demo."))
os.environ.update(
    GDK_BACKEND="x11",
    XDG_DATA_HOME=str(work / "data"),
    XDG_CONFIG_HOME=str(work / "config"),
    XDG_STATE_HOME=str(work / "state"),
)

from clip5.app import Clip5Application  # imports Gtk 3.0 before anything else

from gi.repository import Gdk, GLib, Gtk

from clip5.hud_card import EntryCard

APP_ID = "io.github.basemnassar11.Clip5"
FPS = 30
BACKGROUND = "0x1e1c18"  # the dark HUD body, so the padded canvas blends in
app = Clip5Application()
recorder: dict[str, object] = {}


def widgets(root: Gtk.Widget) -> Iterator[Gtk.Widget]:
    yield root
    if isinstance(root, Gtk.Container):
        for child in root.get_children():
            yield from widgets(child)


def card(text: str) -> EntryCard:
    return next(w for w in widgets(app._window) if isinstance(w, EntryCard) and w.view.text == text)


def copy(text: str) -> None:
    # wl-copy stays alive to serve the clipboard: keep it off our stdout.
    proc = subprocess.Popen(
        ["wl-copy"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    assert proc.stdin is not None
    proc.stdin.write(text.encode())
    proc.stdin.close()


def press(widget: Gtk.Widget, then: Callable[[], object]) -> None:
    """Show a brief hover-and-press state, then run the widget's own handler."""
    flags = Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.ACTIVE
    widget.set_state_flags(flags, False)

    def release() -> bool:
        widget.unset_state_flags(flags)
        then()
        return False

    GLib.timeout_add(220, release)


class LeftRelease:
    button = 1


def pin(text: str) -> None:
    target = card(text)
    button = next(
        w
        for w in widgets(target)
        if isinstance(w, Gtk.Button) and w.get_style_context().has_class("clip5-pin-toggle")
    )
    press(button, button.clicked)


def copy_back(text: str) -> None:
    target = card(text)
    press(target, lambda: target._on_button_release(target, LeftRelease()))


def start_recording() -> None:
    gdk_window = app._window.get_window()
    w, h = gdk_window.get_width(), gdk_window.get_height()
    channels = Gdk.pixbuf_get_from_window(gdk_window, 0, 0, w, h).get_n_channels()
    proc = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-use_wallclock_as_timestamps", "1",
         "-f", "rawvideo", "-pix_fmt", "rgba" if channels == 4 else "rgb24",
         "-s", f"{w}x{h}", "-i", "-", "-fps_mode", "cfr", "-r", str(FPS),
         "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", str(work / "raw.mp4")],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    recorder["proc"] = proc

    def grab() -> bool:
        if "stop" in recorder:
            return False
        pixbuf = Gdk.pixbuf_get_from_window(gdk_window, 0, 0, w, h)
        stride, data = pixbuf.get_rowstride(), pixbuf.get_pixels()
        proc.stdin.write(b"".join(data[y * stride : y * stride + w * channels] for y in range(h)))
        return True

    GLib.timeout_add(1000 // FPS, grab)


def stop_and_quit() -> None:
    recorder["stop"] = True
    proc = recorder["proc"]
    assert isinstance(proc, subprocess.Popen) and proc.stdin is not None
    proc.stdin.close()
    proc.wait()
    app.quit()


PIN = "kubectl get pods -n payments --watch"
TIMELINE: list[tuple[float, Callable[[], object]]] = [
    (1.0, lambda: copy("git rebase -i origin/main --autosquash")),
    (2.4, lambda: copy("docker compose logs -f --tail=200 api")),
    (3.8, lambda: copy(PIN)),
    (5.2, lambda: copy("SELECT id, status FROM jobs WHERE status = 'failed'")),
    (7.0, lambda: pin(PIN)),
    (8.6, lambda: copy("export AWS_PROFILE=staging-readonly")),
    (10.2, lambda: copy_back(PIN)),
    (12.4, lambda: copy("npm run build -- --watch")),
    (15.0, stop_and_quit),
]


def play() -> bool:
    start_recording()
    for at, step in TIMELINE:
        GLib.timeout_add(int(at * 1000), lambda step=step: bool(step()) and False)
    return False


def export(outdir: Path) -> None:
    raw = work / "raw.mp4"
    outdir.mkdir(parents=True, exist_ok=True)
    mp4 = outdir / "clip5-demo.mp4"
    pad = f"scale=760:-2:flags=lanczos,pad=1080:1350:(ow-iw)/2:(oh-ih)/2:color={BACKGROUND}"
    gif = ("fps=12,split[a][b];[a]palettegen=max_colors=64:stats_mode=diff[p];"
           "[b][p]paletteuse=dither=none:diff_mode=rectangle")
    ffmpeg = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(raw)]
    subprocess.run([*ffmpeg, "-vf", pad, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-an", str(mp4)], check=True)
    subprocess.run([*ffmpeg, "-vf", gif, "-loop", "0", str(ROOT / "docs" / "demo.gif")], check=True)
    print(f"{mp4}\n{ROOT / 'docs' / 'demo.gif'}")


def main() -> int:
    running = subprocess.run(
        ["gdbus", "call", "--session", "--dest", "org.freedesktop.DBus",
         "--object-path", "/org/freedesktop/DBus",
         "--method", "org.freedesktop.DBus.NameHasOwner", APP_ID],
        capture_output=True, text=True,
    ).stdout
    if "true" in running:
        sys.exit("record_demo: Clip5 is already running; quit it so the demo gets a fresh instance")
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Videos"
    GLib.timeout_add(1500, play)  # let the HUD map first
    status = app.run([sys.argv[0], "--show"])
    if status == 0:
        export(outdir)
    return status


if __name__ == "__main__":
    sys.exit(main())
