# Platform canary

Clip5 depends on a GTK3 X11 client running through XWayland, with a clipboard bridge that works in both directions. This canary proves the platform before the application relies on it.

## Run

```bash
bash scripts/check-env.sh
python3 scripts/probe_clipboard.py
```

Run from the repository root. Both commands exit nonzero on failure.

## What the preflight checks

- The session type, `DISPLAY`, and `WAYLAND_DISPLAY`.
- That `GDK_BACKEND` does not force native Wayland.
- Python GTK3, GdkX11, and AyatanaAppIndicator3.
- The Ubuntu AppIndicator extension is enabled.
- The GNOME media-keys and custom-keybinding schemas are present.
- The monitor geometry, workarea, scale factor, theme, and color scheme.
- `wl-copy`, `wl-paste`, and `gsettings` are available.

## What the bridge probe checks

- **Wayland-to-X11:** a native Wayland `wl-copy` selection is observed by an X11 GTK3 clipboard watcher.
- **X11-to-Wayland:** text owned by an X11 GTK3 client is readable through `wl-paste`.

The probe uses `GDK_BACKEND=x11` and the aliased XWayland display for the X11 side. It does not use `xclip`, `xsel`, `xdotool`, `xprop`, or `xrandr`.

## PASS criteria

- `check-env.sh` ends with `RESULT: PASS`.
- `probe_clipboard.py` prints `PASS wayland-to-x11`, `PASS x11-to-wayland`, and `RESULT: PASS`.

## Notes

- The probe replaces the clipboard with random test tokens. It snapshots the prior text selection and restores it when possible. Clipboard content is never printed.
- The restoration is owned by `wl-copy`; that process is the clipboard owner, not a probe helper. Other probe processes are terminated.
- This is a live platform gate, not the automated `ClipController` test seam.
- If the preflight fails, do not start Clip5 application work until the missing platform capability is resolved.

## Verified

Recorded on the target Ubuntu GNOME Wayland machine:

- Preflight: PASS. The X11 backend reports `X11Display`, workarea `1920x1101+0+32`, scale 1, Yaru-blue-dark, `prefer-dark`, and the Ubuntu AppIndicator extension enabled.
- Wayland-to-X11 observation: PASS.
- X11-to-Wayland readability: PASS.
- Probe cleanup: the watcher, X11 owner, and test `wl-copy` processes are terminated. The restored clipboard text is served by a `wl-copy` process, which is the clipboard owner rather than a probe helper.
