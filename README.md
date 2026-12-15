# Clip5

Clip5 is a small floating clipboard-history HUD for Ubuntu GNOME. It keeps five recent text values and five pinned values by default (each configurable up to 20) available for one-click copying, without a browser-style history panel or a permanent dock icon.

![Clip5 demo: copied text lands in Recents, one is pinned, and a click copies the Pin back](docs/demo.gif)

Clip5 runs as a **GTK3 client on XWayland**. Mutter exposes no wlroots data-control protocol, and GTK4 removed the always-on-top, skip-taskbar, and move-drag APIs the HUD needs. The decision and its consequences are recorded in [docs/adr/0001-gtk3-xwayland.md](docs/adr/0001-gtk3-xwayland.md).

## What it does

- Captures text copied to the CLIPBOARD selection, event-driven and without polling.
- Keeps up to five **Recents** by default (the **Recents Capacity**), newest first, with exact-match deduplication and promotion.
- Keeps up to five **Pins** by default (the **Pin Limit**) above Recents, exempt from eviction.
- Optionally keeps an **Archive** of past Captures in a private SQLite file, off by default and reached only from the CLI.
- Writes an Entry back to the clipboard on a single click and shows an inline "Copied!" confirmation. It never reorders the list under the pointer.
- Prevents its own Copy-back from becoming a new Entry with the **Loop Guard**.
- Rejects blank, whitespace-only, NUL-containing, non-text, and oversized (over 64 KiB) payloads.
- Pauses recording for the current session; Pause is never persisted.
- Applies a **Sensitive Filter** to private-key blocks and user regexes before capture.
- Collapses to a compact **Pill** showing the Entry count and Pause state.
- Remembers its position and follows the GNOME dark/light color scheme.
- Provides a tray menu, an opt-in `Super+Shift+V` shortcut, and opt-in XDG autostart.
- Runs as one process; CLI commands are routed to the running instance.

See [GLOSSARY.md](GLOSSARY.md) for the domain vocabulary.

## Requirements

- Ubuntu GNOME on a Wayland session with XWayland enabled, or an X11 GNOME session. The app forces the X11 GDK backend and refuses native Wayland.
- Python 3.11 or newer.
- PyGObject with GTK 3.24, GdkX11, and AyatanaAppIndicator3.
- The Ubuntu AppIndicator extension (`ubuntu-appindicators@ubuntu.com`) for the tray.
- `gsettings` for the opt-in GNOME shortcut.
- `wl-clipboard` only for the platform canary; the application uses the GTK clipboard directly.
- `desktop-file-utils` and `hicolor-icon-theme` tooling are optional but used by the installer when present.

`xclip`, `xsel`, `xdotool`, `xprop`, and `xrandr` are not required and are not used.

## Install

From the repository root:

```bash
./install.sh
```

The installer is rootless and per-user. It installs:

- the package under `$XDG_DATA_HOME/clip5/app/clip5`
- a launcher at `~/.local/bin/clip5`
- icons under the user hicolor theme
- `~/.local/share/applications/io.github.basemnassar11.Clip5.desktop`

It validates the desktop entry when `desktop-file-validate` is available. Launch **Clip5** from the App Grid or run `clip5`.

Optional integrations:

```bash
./install.sh --autostart          # start Clip5 at login
./install.sh --shortcut           # install Super+Shift+V
./install.sh --autostart --shortcut
```

The equivalent Make targets are `make install`, `make install-autostart`, `make install-shortcut`, and `make install-all`.

### Uninstall

```bash
./uninstall.sh            # removes the app; preserves history/config/logs
./uninstall.sh --purge    # removes history, config, and logs too
```

The uninstaller removes the launcher, app payload, icons, desktop entry, autostart entry, and Clip5's shortcut binding. It does not touch unrelated keybindings.

## Use

Run `clip5` or launch it from the App Grid. The HUD opens at the bottom-right of the workarea on first run.

- **Copy-back**: click a card. The text is written to the clipboard and a "Copied!" confirmation appears briefly. The HUD stays open.
- **Pin/Unpin**: use the Pin button on a card. Pins are limited by the Pin Limit (five by default) and never consume Recents slots.
- **Delete**: use the `×` button on a card.
- **Clear All**: use the footer control.
- **Pause/Resume**: use the header control or the tray. Existing Entries remain visible while paused.
- **Collapse**: use the header collapse control. The Pill shows the Entry count and a Pause dot; click it to expand, drag it to move.
- **Move**: drag the expanded header or the Pill. Card clicks always copy.
- **Tray**: Show/Hide, Pause/Resume, Clear All, Global shortcut, Start at login, and Quit.
- **Global shortcut**: after `./install.sh --shortcut`, press `Super+Shift+V` to toggle the HUD. GNOME reserves `Super+V` for the message tray, so Clip5 uses `Super+Shift+V`.

### Commands

A second invocation routes its command to the running instance and exits.

| Command | Behavior |
| --- | --- |
| `clip5` / `--show` | Show the HUD |
| `clip5 --hide` | Hide the HUD and keep recording |
| `clip5 --toggle` | Show a hidden HUD or hide a visible one |
| `clip5 --pause` | Pause recording for this session |
| `clip5 --resume` | Resume recording |
| `clip5 --clear` | Remove all Pins and Recents |
| `clip5 --quit` | Flush history and exit |
| `clip5 --version` | Print the version without a display |
| `clip5 --install-shortcut` | Install the opt-in keybinding |
| `clip5 --uninstall-shortcut` | Remove the Clip5 keybinding |
| `clip5 --install-autostart` | Install the XDG autostart entry |
| `clip5 --uninstall-autostart` | Remove the autostart entry |
| `clip5 --archive-search QUERY` | List archived text containing QUERY, ignoring case, newest first (`''` lists all); runs locally, no display needed |
| `clip5 --archive-copy ID` | Copy archived record ID to the clipboard through the running instance |
| `clip5 --archive-clear` | Delete every archived record; runs locally, no display needed |

## Configuration

Configuration is JSON at `$XDG_CONFIG_HOME/clip5/config.json` (fallback `~/.config/clip5/config.json`). The file is created on the first position save. Example:

```json
{
  "version": 1,
  "window_x": 1510,
  "window_y": 900,
  "recents_capacity": 5,
  "pin_limit": 5,
  "archive_enabled": false,
  "archive_max_records": 1000,
  "sensitive_filter_enabled": true,
  "filter_patterns": [
    "AKIA[0-9A-Z]{16}",
    "secret-[0-9]+"
  ]
}
```

- `window_x` / `window_y`: remembered absolute HUD position. Missing or off-screen coordinates are clamped into the monitor workarea.
- `sensitive_filter_enabled`: enables the built-in PEM, OpenSSH, and PGP private-key patterns plus `filter_patterns`. Defaults to `true`.
- `filter_patterns`: user regular expressions. Invalid expressions are skipped with a content-free warning. Filtered text is never shown or logged.
- `recents_capacity` / `pin_limit`: the Recents Capacity and Pin Limit, each an integer from 1 to 20. Defaults to 5; any other value falls back to 5. Changes apply on restart. Lowering `recents_capacity` drops the oldest Recents; lowering `pin_limit` keeps every existing Pin and refuses new ones until you are under the limit.
- `archive_enabled`: turns the Archive on. Defaults to `false`. See [Archive](#archive).
- `archive_max_records`: the Archive's cap, a positive integer. Defaults to 1000. Past it, the records seen longest ago are removed; a lowered cap applies on the next start.
- Pause is session-only and has no configuration field.

The config directory is mode 0700 and the file mode 0600. A corrupt config is set aside and defaults are used.

History and state:

- `$XDG_DATA_HOME/clip5/history.json`: versioned JSON with `pins` and `recents`; mode 0600; directory 0700.
- `$XDG_DATA_HOME/clip5/archive.db`: the opt-in Archive (SQLite); mode 0600; only created once the Archive is enabled.
- `$XDG_STATE_HOME/clip5/clip5.log`: private, rotating, content-free diagnostics; mode 0600.
- `$XDG_CONFIG_HOME/autostart/io.github.basemnassar11.Clip5.desktop`: opt-in autostart entry.
- `$XDG_DATA_HOME/applications/io.github.basemnassar11.Clip5.desktop`: App Grid entry.

A corrupt history file is renamed to `history.json.corrupt-<timestamp>` and the app starts empty. History is plain JSON, protected only by filesystem permissions; it is not encrypted. Clearing all Entries removes their history on the next save.

## Archive

The Archive keeps Captures after they fall out of Recents, so an older value can be found again. It is **off by default**. Turn it on with `"archive_enabled": true` in `config.json` and restart Clip5.

- It holds one record per distinct text, with when it was first and last seen and how many times it was Captured. Copying the same text again updates its record.
- It records only Captures: nothing while Paused, nothing the Sensitive Filter rejects, and never Clip5's own Copy-back.
- It is never shown on the HUD. Use `clip5 --archive-search QUERY` to find a record and `clip5 --archive-copy ID` to copy it back.
- Deleting an Entry or using Clear All on the HUD does not touch the Archive. Only `clip5 --archive-clear` empties it. Adding a filter pattern later does not remove records already archived.
- Turning the Archive off stops recording but keeps the file; clear it first, or delete `archive.db`, if you want the records gone.
- A corrupt `archive.db` is renamed to `archive.db.corrupt-<timestamp>` and a new one is started.

**The privacy trade-off:** with the Archive on, up to `archive_max_records` past clipboard values sit on disk in plain SQLite, protected only by filesystem permissions and not encrypted. Anything you copy that the Sensitive Filter does not catch, such as a password copied from a password manager, can end up there. Leave it off if that matters to you, or add `filter_patterns` for your secrets.

## Privacy and scope

- Clipboard scope is the CLIPBOARD selection, text only. PRIMARY, images, files, and rich formats are not captured.
- No network access, telemetry, accounts, or sync.
- Logs never contain clipboard text, filter candidates, or history contents. Skipped decisions are logged as content-free event names.
- A filtered item is skipped silently and never persisted.
- Copy-back only writes to the clipboard. Clip5 never injects keystrokes or auto-pastes; injecting keystrokes into native Wayland apps would require `ydotool` or root.
- Out of scope for v1: settings GUI, image/file history, native Wayland mode, GNOME Shell extension, systemd user service, `.deb`, and sync.

## Troubleshooting

**"native Wayland is not supported"**: Clip5 needs XWayland. Check `echo "$DISPLAY"` and `echo "$GDK_BACKEND"`; unset `GDK_BACKEND` or set it to `x11`. Start from an Ubuntu GNOME session with XWayland enabled.

**Tray icon is missing**: confirm the Ubuntu AppIndicator extension is enabled:

```bash
gnome-extensions list --enabled | grep ubuntu-appindicators
```

If it is disabled, the Pill and CLI commands still work.

**Shortcut install is refused**: another GNOME binding already uses `Super+Shift+V`. Clip5 refuses rather than overwrite it. Inspect custom bindings with `gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings` or remove the conflicting binding first.

**Shortcut does nothing**: confirm the keybinding was installed after the launcher existed:

```bash
clip5 --install-shortcut
```

The custom command points at the installed launcher (`~/.local/bin/clip5` by default) with `--toggle`.

**Autostart does not launch**: confirm the entry exists at `~/.config/autostart/io.github.basemnassar11.Clip5.desktop` and that its `Exec` points at the installed launcher. Log out and back in after enabling it.

**No clipboard events**: run the platform canary:

```bash
bash scripts/check-env.sh
python3 scripts/probe_clipboard.py
```

The canary replaces the clipboard with random tokens and restores the prior text when possible. It never prints clipboard content. The restoration is owned by `wl-copy`, which is the clipboard owner rather than a probe helper.

**The HUD is off-screen after a monitor change**: Clip5 clamps the saved position into the current workarea on startup and monitor changes. If the stored position is still awkward, edit or remove `config.json`.

**History did not survive a crash**: saves are debounced and flushed on clean shutdown. A hard kill may lose the most recent captures; corrupt files are quarantined on the next start.

**AppIndicator deprecation warning**: `libayatana-appindicator` prints a deprecation warning. It is informational; the tray still works.

## Development

```bash
python3 -m pytest -q          # controller-seam tests
bash scripts/check-env.sh     # platform preflight
python3 scripts/probe_clipboard.py  # live bidirectional bridge canary
make install                  # rootless install
```

The automated tests use one seam: `ClipController`, driven by a fake clipboard monitor and a fake clipboard writer, with the real history engine, filter, and storage behind it. UI, tray, shortcut, and autostart behavior are verified manually.

Architecture pointers:

- [GLOSSARY.md](GLOSSARY.md)
- [docs/adr/0001-gtk3-xwayland.md](docs/adr/0001-gtk3-xwayland.md)
- [docs/platform-canary.md](docs/platform-canary.md)
- [docs/release-checklist.md](docs/release-checklist.md)

## Contributing

Issues are welcome: bug reports, desktop quirks and ideas. Before you open a pull request, open an issue first to agree on the change. Pull requests are considered case by case, because Clip5 keeps its scope deliberately small.

## Security

Report a vulnerability privately through GitHub's [private vulnerability reporting](https://github.com/basemnassar11/clip5/security/advisories/new), not in a public issue.

## License

[MIT](LICENSE)
