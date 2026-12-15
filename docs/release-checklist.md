# Clip5 release checklist

Verified on the target Ubuntu GNOME Wayland machine with XWayland (`DISPLAY=:0`), a single 1920x1200 monitor at scale 1, and `prefer-dark`.

## Automated gates

- [x] `python3 -m pytest -q` - **118 passed** on the integration branch.
- [x] `bash scripts/check-env.sh` - `RESULT: PASS`. The X11 backend reports `X11Display`, workarea `1920x1101+0+32`, Yaru-blue-dark, `prefer-dark`, and the Ubuntu AppIndicator extension enabled.
- [x] `python3 scripts/probe_clipboard.py` - `PASS wayland-to-x11`, `PASS x11-to-wayland`, `RESULT: PASS`.
- [x] Startup smoke, visible and hidden HUD - no traceback; clean SIGTERM shutdown; no lingering application process.
- [x] Live Capture check - a `wl-copy` token appeared in `history.json`; the app persisted it with mode 0600 and directory 0700.
- [x] Log privacy check - the captured token did not appear in `clip5.log`; mode 0600.
- [x] Packaging install, desktop-entry validation, reinstall, uninstall, preserve, and purge checks in an isolated prefix; `desktop-file-validate` passed.
- [x] Shortcut installer/uninstaller in an isolated keyfile GSettings backend; no real GNOME keybinding was changed.
- [x] Autostart install/uninstall in an isolated `XDG_CONFIG_HOME`; the entry pointed at the installed launcher.
- [x] Uninstall removed the shortcut and autostart integrations while preserving history, config, and logs; `--purge` removed all three.

## Performance

Method: the app ran for 6 seconds to settle, then `/proc/<pid>/stat` `utime+stime` was sampled over 20 seconds; RSS came from `ps -o rss=`. Copy-back latency is the controller path over 10,000 iterations with a fake writer; the real GTK clipboard write is asynchronous and the click path is manual.

| Measurement | Result | Target |
| --- | --- | --- |
| Idle CPU, HUD visible | 0.000% | below 0.5% |
| Idle CPU, HUD hidden | 0.050% | below 0.5% |
| RSS, HUD visible | 59.9 MB | below 150 MB |
| RSS, HUD hidden | 55.7 MB | below 150 MB |
| Copy-back controller path | 0.0017 ms average | below 300 ms |
| Entry cap | 5 Recents, 5 Pins | 5 / 5 |
| Entry size cap | 64 KiB | 64 KiB |

The first 6-second sample after launch showed a 5% average because it included GTK and tray startup; the 20-second steady-state sample is the meaningful idle figure.

## Manual desktop acceptance

These require a logged-in GNOME session and a human at the display. The code and startup smokes are in place; the checks below are the remaining release sign-off.

- [ ] App Grid: install, search for Clip5, confirm the icon, launch it.
- [ ] HUD: undecorated, 380px, Always-on-top over Files, Sticky across workspaces, absent from the taskbar and Alt-Tab.
- [ ] Capture: copy in a native Wayland app; the card appears.
- [ ] Copy-back: click the card; paste into a native Wayland app; "Copied!" appears; no duplicate Entry.
- [ ] Recents: six unique copies evict the oldest; re-copying promotes without duplicating.
- [ ] Pins: pin/unpin, Pin Limit refusal, Pins above Recents, pinned Entries survive eviction.
- [ ] Delete and Clear All: both sections, no accidental Copy-back.
- [ ] Pause: pause stops new captures, existing Entries remain, resume captures only the next change.
- [ ] Sensitive Filter: a PEM/OpenSSH private-key block is skipped; a user regex is applied; invalid regex warning is content-free.
- [ ] Collapse/Pill: click expands, drag moves, count and pause dot are accurate.
- [ ] Position: drag the header, restart, confirm the position; move a monitor/change resolution and confirm clamping.
- [ ] Theme: switch GNOME dark/light; HUD updates without restart.
- [ ] Tray: icon appears; Show/Hide, Pause/Resume, Clear All, Global shortcut, Start at login, Quit all work.
- [ ] Shortcut: install, press `Super+Shift+V` while a native Wayland app is focused, confirm toggle; uninstall.
- [ ] Autostart: enable, log out/in, confirm exactly one instance and a visible HUD.
- [ ] Clean shutdown: Quit and SIGTERM; history flushes; no process remains.

## Known warnings and limitations

- `libayatana-appindicator` prints a deprecation warning on startup. It is informational; the tray is functional.
- The tray uses the theme's `edit-copy-symbolic` icon. The full-color app icon is installed for the App Grid.
- The HUD is an XWayland window. Native Wayland scaling/animations do not apply to it, and native Wayland is refused.
- No auto-paste, image/file history, PRIMARY selection, settings GUI, sync, network, GNOME Shell extension, systemd service, or `.deb` in v1.
- History is plain JSON protected by filesystem permissions, not encryption.

## Release decision

Code and automated gates pass. The unchecked manual desktop checks above are the final sign-off before tagging a release; no known code defect blocks them.
