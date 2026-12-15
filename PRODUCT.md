# Product

<!-- impeccable:product-schema 1 -->

## Platform

gtk-desktop

Native GTK 3.24 desktop app for Ubuntu GNOME, running on XWayland (see `docs/adr/0001-gtk3-xwayland.md`). This is not a web app: styling is GTK CSS (`clip5/theme.py`), which supports only a subset of web CSS, and the HUD should follow GNOME desktop conventions. None of Impeccable's `web`/`ios`/`android`/`adaptive` values fits, so treat it as its own platform.

## Users

Developers and power users on Ubuntu GNOME who keep re-copying a handful of commands, tokens, IDs, paths and snippets while they code or do ops work. They want the last few copies and a few standing values one click away, without opening a menu or searching a history.

## Product Purpose

Clip5 is a small floating clipboard-history HUD. It captures text copied to the CLIPBOARD selection, keeps five **Recents** and five **Pins** by default (the **Recents Capacity** and **Pin Limit**, each configurable up to 20), and writes any **Entry** back to the clipboard in one click (**Copy-back**). It succeeds when re-copying something recent or standing takes one glance and one click, and it never gets in the way of the work in front of it.

## Positioning

- **Tiny by design:** five Recents and five Pins by default. The HUD never becomes an endless history; an opt-in, capped **Archive** of past Captures is reached only from the CLI.
- **Always-visible HUD:** a floating, always-on-top surface you click once, not a menu you open first. It collapses to a **Pill**.
- **Privacy-first:** a **Sensitive Filter** for private keys and user regexes, no network, telemetry or sync, content-free logs, and no keystroke injection or auto-paste.
- **No Shell extension:** a plain app, so it survives GNOME upgrades that break extensions (unlike Clipboard Indicator or GPaste).

## Operating Context

The HUD sits at the edge of the screen, above editors, terminals and browsers, on every workspace (**Sticky**, **Always-on-top**). Users interact with it in quick glances between other tasks. It also offers a tray menu (AppIndicator), an opt-in `Super+Shift+V` toggle, XDG autostart and a CLI routed to the single running instance. The dark/light theme follows GNOME's color-scheme.

## Capabilities and Constraints

- Text only, from the CLIPBOARD selection. PRIMARY, images, files and rich formats are out of scope.
- It rejects blank and whitespace-only text, text containing NUL and payloads over 64 KiB. A filtered item is skipped silently and never shown.
- Clicking a card copies it and shows an inline "Copied!". The list never reorders under the pointer.
- The **Archive** is off by default, capped (1000 records by default), and never shown on the HUD. Deleting or clearing Entries leaves it alone; only an explicit CLI command empties it.
- **Pause** lasts for the session only. **Notices** explain why an action did not take effect.
- Drag the header or the Pill to move the HUD. Its position is remembered and clamped to the workarea.
- GTK4 is ruled out because it lacks the always-on-top, skip-taskbar and move-drag APIs. Native Wayland is unsupported.
- Out of scope for v1: a settings GUI, image/file history, native Wayland, a Shell extension, a `.deb` package and sync.
- Use the vocabulary in `GLOSSARY.md` (Entry, Recents, Pin, Copy-back, Notice, Pill, HUD and the rest) and avoid its listed synonyms in UI copy.

## Brand Commitments

- Name: **Clip5**. App ID: `io.github.basemnassar11.Clip5`.
- Icons: `data/io.github.basemnassar11.Clip5.svg` and `data/io.github.basemnassar11.Clip5-symbolic.svg`.
- Voice: plain, short and literal, as in "Copied!", "Pause" and "Resume".

## Evidence on Hand

There are no testimonials, user counts, benchmarks or press, so don't fabricate any. The README and GLOSSARY are the source of product truth.

## Product Principles

1. Stay out of the way: one glance and one click, with nothing moving under the pointer.
2. Small on purpose: limits like five Recents and five Pins by default are features, not gaps to fill.
3. Private by default: nothing leaves the machine, and filtered text is never shown or logged.
4. Native and durable: a plain GTK app that follows GNOME conventions and outlasts Shell upgrades.

## Accessibility & Inclusion

Buttons set accessible names that match their tooltips (`clip5/hud_card.py`). The HUD follows the system dark/light scheme. No formal standard has been chosen yet.
