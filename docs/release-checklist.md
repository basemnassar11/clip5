# Clip5 release checklist

Verified on the target Ubuntu GNOME Wayland machine with XWayland (`DISPLAY=:0`), a single 1920x1200 monitor at scale 1, and `prefer-dark`.

## Automated gates

- [x] `python3 -m pytest -q` - **121 passed** on the integration branch.
- [x] `bash scripts/check-env.sh` - `RESULT: PASS`. The X11 backend reports `X11Display`, workarea `1920x1101+0+32`, Yaru-blue-dark, `prefer-dark`, and the Ubuntu AppIndicator extension enabled.
- [x] `python3 scripts/probe_clipboard.py` - `PASS wayland-to-x11`, `PASS x11-to-wayland`, `RESULT: PASS`.
- [x] Startup smoke, visible and hidden HUD - no traceback; clean SIGTERM shutdown; no lingering application process.
- [x] Live Capture check - a `wl-copy` token appeared in `history.json`; the app persisted it with mode 0600 and directory 0700; `captured_at` is a wall-clock timestamp.
- [x] Log privacy check - the captured token did not appear in `clip5.log`; mode 0600.
- [x] Packaging install, desktop-entry validation, reinstall, uninstall, preserve, and purge checks in an isolated prefix; `desktop-file-validate` passed.
- [x] Shortcut installer/uninstaller in an isolated keyfile GSettings backend; no real GNOME keybinding was changed. A reversed-modifier binding (`<Shift><Super>v`) is correctly refused.
- [x] Autostart install/uninstall in an isolated `XDG_CONFIG_HOME`; the entry pointed at the installed launcher.
- [x] Uninstall removed the shortcut and autostart integrations while preserving history, config, and logs; `--purge` removed all three.

## Performance

Method: the app ran for 6 seconds to settle, then `/proc/<pid>/stat` `utime+stime` was sampled over 20 seconds; RSS came from `ps -o rss=`. Capture latency was measured live by timing `wl-copy` until the history file appeared, three samples with a warm app. The 250 ms save debounce is part of that upper bound; the HUD render is notified synchronously before the debounced save, so the displayed card appears earlier. The controller Copy-back path was also sampled separately with a fake writer.

| Measurement | Result | Target |
| --- | --- | --- |
| Idle CPU, HUD visible | 0.000% | below 0.5% |
| Idle CPU, HUD hidden | 0.050% | below 0.5% |
| RSS, HUD visible | 59.9 MB | below 150 MB |
| RSS, HUD hidden | 55.7 MB | below 150 MB |
| Capture-to-persisted-history upper bound | 298-314 ms (3 live samples) | includes the 250 ms save debounce; HUD render is earlier |
| Controller Copy-back path | 0.0017 ms average | controller-only, not the display metric |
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
- [ ] Window-manager close: Alt+F4 on the focused HUD hides it (no destroy); the tray then offers "Show HUD", and the tray, shortcut and CLI show it again.
- [ ] Collapse/Pill: click expands, drag moves, count and pause dot are accurate.
- [ ] Position: drag the header, restart, confirm the position; move a monitor/change resolution and confirm clamping. After unplugging the monitor that held the HUD, confirm it appears in the bottom-right corner of the primary monitor.
- [ ] Theme: switch GNOME dark/light; HUD updates without restart.
- [ ] Tray: icon appears; Show/Hide, Pause/Resume, Clear All, Global shortcut, Start at login, Quit all work.
- [ ] Shortcut: install, press `Super+Shift+V` while a native Wayland app is focused, confirm toggle; uninstall.
- [ ] Autostart: enable, log out/in, confirm exactly one instance and a visible HUD.
- [ ] Clean shutdown: Quit and SIGTERM; history flushes; no process remains.

## Known warnings and limitations

- `libayatana-appindicator` prints a deprecation warning on startup. It is informational; the tray is functional.
- The tray uses the installed application icon when the icon theme can find it, and falls back to `edit-copy-symbolic` when running from an uninstalled checkout.
- The HUD is an XWayland window. Native Wayland scaling/animations do not apply to it, and native Wayland is refused.
- No auto-paste, image/file history, PRIMARY selection, settings GUI, sync, network, GNOME Shell extension, systemd service, or `.deb` in v1.
- History is plain JSON protected by filesystem permissions, not encryption.

## Review fixes

The code review's actionable findings were applied on the review-fix branch:

- Shortcut conflicts are normalized across modifier order (`<Shift><Super>v` is refused).
- Tray Pause/Resume label and check state follow the controller; the tray uses the installed app icon when available.
- Capturing pinned text no longer rewrites unchanged history.
- The save debounce is 250 ms as specified.
- Capture and pin timestamps use wall-clock time; Pins persist `pinned_at`.
- The HUD uses an RGBA rounded surface when compositing is available and falls back to an opaque square.
- The Pin control is disabled with an explanation at the Pin Limit.
- Copy failure produces a brief HUD error state.
- The installed launcher forces `GDK_BACKEND=x11`.

Remaining review notes are style/refactor judgement calls (shared atomic-write helpers, action clumps, a second lightweight CLI test surface, and optional config fields). They are not behavioral release blockers.

## Release decision

Code and automated gates pass. The unchecked manual desktop checks above are the final sign-off before tagging a release; no known code defect blocks them.

## Cut the release

1. Tag the merged commit on main: `git tag -a vX.Y.Z <sha> -m "Clip5 X.Y.Z"`, then `git push origin vX.Y.Z`. The tag matches `__version__` on that commit.
2. `gh release create vX.Y.Z --verify-tag --title "Clip5 X.Y.Z" --notes "..."`. Keep the notes short: what changed for users, and the install line.
3. Check it logged out: `curl -sL -o /dev/null -w '%{http_code}' https://github.com/basemnassar11/clip5/releases/tag/vX.Y.Z` prints `200`.
