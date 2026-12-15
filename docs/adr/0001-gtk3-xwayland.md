# Run Clip5 as a GTK3 client on XWayland

Clip5 must watch the clipboard in the background and keep a frameless HUD above other windows on Ubuntu GNOME's Wayland session. Mutter exposes no wlroots data-control (so `wl-paste --watch` cannot observe changes), ignores always-on-top for native Wayland windows, and GTK4 removed the window hints Clip5 needs; AyatanaAppIndicator is GTK3-only. We therefore run Clip5 as one GTK3 process forced onto the X11 backend, where the Mutter clipboard bridge, `Gtk.Clipboard` change events, `set_keep_above`, and the tray indicator all work together. The bridge was verified in both directions on the target machine.

## Considered Options

- **GTK4 native + GNOME Shell extension**: would permit native Wayland monitoring and above-state, but adds a shell extension requiring installation and re-login, a separate GTK3 tray process, and more failure modes.
- **GTK4 on XWayland**: keeps GTK4 styling but has no keep-above or taskbar APIs, requiring raw Xlib hints and a separate GTK3 tray process.

## Consequences

Clip5 requires XWayland, which Ubuntu GNOME enables by default; without `DISPLAY` it refuses to start rather than degrade silently. The HUD is an X11 window, so native Wayland fractional scaling and compositor animations do not apply to it. The tray icon depends on Ubuntu's AppIndicator extension.
