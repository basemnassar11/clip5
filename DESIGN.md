---
name: Clip5
description: A quiet clipboard instrument at the edge of a GNOME desktop.
colors:
  # Dark scheme (default when the desktop gives no preference)
  surface-dark: "#1c1c1f"
  card-dark: "#242428"
  card-hover-dark: "#2e2e34"
  control-hover-dark: "#3a3a42"
  hairline-dark: "#34343a"
  hairline-strong-dark: "#4b4b55"
  ink-dark: "#f2f2f5"
  ink-strong-dark: "#ffffff"
  ink-muted-dark: "#a0a0a8"
  ink-quiet-dark: "#9a9aa6"
  ink-section-dark: "#8d8d99"
  pin-steel-dark: "#4a7fa8"
  pin-steel-fill-dark: "#22303a"
  pin-steel-ink-dark: "#7fb3d5"
  pause-amber-dark: "#f5c451"
  pause-amber-fill-dark: "#4a3a10"
  notice-amber-dark: "#e5b567"
  copied-green-dark: "#8ed18e"
  delete-red-dark: "#ff8a8a"
  # Light scheme
  surface-light: "#f7f7f9"
  card-light: "#ffffff"
  card-hover-light: "#ededf2"
  hairline-light: "#dedee4"
  hairline-strong-light: "#c3c3cd"
  ink-light: "#1c1c1f"
  ink-strong-light: "#111114"
  ink-muted-light: "#5f5f69"
  pin-steel-light: "#8fb8d8"
  pin-steel-fill-light: "#e8f1f8"
  pin-steel-ink-light: "#2f6f9f"
  pause-amber-light: "#8a5a00"
  pause-amber-fill-light: "#fbe9bd"
  copied-green-light: "#1a7f37"
  delete-red-light: "#c0392b"
typography:
  title:
    fontFamily: "system-ui (GTK default)"
    fontSize: "13px"
    fontWeight: 700
  body:
    fontFamily: "system-ui (GTK default)"
    fontSize: "12px"
    fontWeight: 400
  entry:
    fontFamily: "monospace"
    fontSize: "12px"
    fontWeight: 400
  control:
    fontFamily: "system-ui (GTK default)"
    fontSize: "11px"
    fontWeight: 600
  section:
    fontFamily: "system-ui (GTK default)"
    fontSize: "10px"
    fontWeight: 700
  badge:
    fontFamily: "system-ui (GTK default)"
    fontSize: "9px"
    fontWeight: 700
rounded:
  control: "3px"
  card: "4px"
  pill: "6px"
  surface: "14px"
spacing:
  xs: "6px"
  sm: "8px"
  md: "10px"
  lg: "14px"
  edge: "16px"
components:
  surface:
    backgroundColor: "{colors.surface-dark}"
    rounded: "{rounded.surface}"
    padding: "14px"
    width: "380px"
  entry-card:
    backgroundColor: "{colors.card-dark}"
    textColor: "{colors.ink-dark}"
    typography: "{typography.entry}"
    rounded: "{rounded.card}"
    padding: "7px 9px"
  entry-card-hover:
    backgroundColor: "{colors.card-hover-dark}"
  pin-card:
    backgroundColor: "{colors.pin-steel-fill-dark}"
    rounded: "{rounded.card}"
    padding: "7px 9px"
  pause-button:
    backgroundColor: "{colors.card-hover-dark}"
    textColor: "{colors.ink-dark}"
    typography: "{typography.control}"
    rounded: "{rounded.card}"
    padding: "1px 8px"
  action-button:
    textColor: "{colors.ink-quiet-dark}"
    typography: "{typography.control}"
    rounded: "{rounded.control}"
    padding: "1px 5px"
  action-button-hover:
    backgroundColor: "{colors.control-hover-dark}"
    textColor: "{colors.ink-strong-dark}"
  paused-indicator:
    backgroundColor: "{colors.pause-amber-fill-dark}"
    textColor: "{colors.pause-amber-dark}"
    typography: "{typography.badge}"
    rounded: "{rounded.control}"
    padding: "1px 6px"
  pill:
    backgroundColor: "{colors.card-dark}"
    rounded: "{rounded.pill}"
    width: "96px"
    height: "34px"
---

# Design System: Clip5

## Overview

**Creative North Star: "The Instrument Panel"**

Clip5 is a gauge mounted at the edge of the desktop. You read it at a glance and touch it once, and it never asks to be looked at. Most of the panel is neutral graphite (or paper gray in light mode), and color is a signal, not decoration: steel blue means pinned, amber means paused or "this didn't happen", and green means copied. Anything that isn't telling you about state stays gray.

The panel sits above editors and terminals all day, so it is dense, flat and quiet. Depth comes from 1px hairlines and small steps in surface lightness, never from shadows or blur. Entry text is set in monospace because what developers copy (commands, tokens, IDs, paths) reads truest that way. Both schemes are hand-tuned pairs in `clip5/theme.py` and switch live with GNOME's color-scheme.

Rejected directions: glassy or blurred overlays, colorful branding or gradients, busy history-manager chrome (search, tabs, timestamps, thumbnails), and emoji or a playful tone.

**Key Characteristics:**
- Neutral graphite or paper surfaces, with color reserved for state.
- Flat: hairline borders and tonal steps only, no shadows.
- Monospace Entries and a small sans UI between 9 and 13px.
- A fixed 380px width and at most ten cards, so the panel never scrolls.
- Hand-paired dark and light stylesheets that follow the system scheme.

## Colors

Low-chroma, slightly cool neutrals carry everything, and three state hues speak only when something is true.

### Primary
- **Pin Steel** (dark `#4a7fa8` border on a `#22303a` fill, light `#8fb8d8` on `#e8f1f8`): marks Pin cards and the PIN badge (`#7fb3d5` / `#2f6f9f`). It is the only accent with a resting presence.

### Secondary
- **Pause Amber** (dark `#f5c451` on `#4a3a10`, light `#8a5a00` on `#fbe9bd`): the PAUSED chip and the tinted title, count and Pill count while recording is paused. A softer **Notice Amber** (`#e5b567` dark) marks Notices.
- **Copied Green** (dark `#8ed18e`, light `#1a7f37`): the inline "Copied!" confirmation, and nothing else.
- **Delete Red** (dark `#ff8a8a`, light `#c0392b`): appears only on hover over the × control.

### Neutral
- **Graphite Surface** (`#1c1c1f`) / **Paper Surface** (`#f7f7f9`): the HUD body.
- **Card** (`#242428` / `#ffffff`), with hover at `#2e2e34` / `#ededf2`: one step off the surface.
- **Hairline** (`#34343a` / `#dedee4`) and **Strong Hairline** (`#4b4b55` / `#c3c3cd`): borders, separators and hover edges.
- **Ink** (`#f2f2f5` / `#1c1c1f`), **Muted Ink** (`#a0a0a8` / `#5f5f69`) and **Section Ink** (`#8d8d99` / `#6b6b76`): text from primary to label.

### Named Rules
**The Signal-Only Rule.** A hue appears only when it reports state (pinned, paused, copied, about to delete). If an element is colored and you can't name the state it reports, it should be neutral.

**The Paired Scheme Rule.** Every color exists as a hand-tuned dark and light pair. Never add a value to one stylesheet without its counterpart in the other.

## Typography

**UI font:** the GTK system font (Ubuntu or Cantarell by default). It is inherited, never bundled.
**Entry font:** `monospace`, so copied text keeps its exact shape.

### Hierarchy
- **Title** (700, 13px): the "Clip5" wordmark in the header.
- **Body** (400, 12px): the Entry count and the empty-state copy.
- **Entry** (monospace 400, 12px): card text, wrapped to at most 2 lines and 36 characters, then ellipsized. The tooltip shows the full text.
- **Control** (600, 11px): Pause, Pin/Unpin, Clear All, "Copied!" (700) and Notices.
- **Section** (700, 10px): the "Pins" and "Recents" labels.
- **Badge** (700, 9px, uppercase): PIN and PAUSED.

## Layout

The window is a fixed 380px wide. It first opens at the bottom-right of the workarea, 16px from the edges, and the user can drag it anywhere. Content sits in a single vertical stack inside 14px padding with a 10px rhythm: header, separator, Pins section, Recents section, separator, footer. Cards within a section sit 6px apart. Header items sit 8px apart, and items inside a card 6px apart. Pins always render above Recents. The list never reorders under the pointer.

## Elevation & Depth

Clip5 has no shadows. Depth is tonal: surface, then card one step lighter (or white in light mode), then hover one step further. A 1px hairline outlines the surface and every card. The window itself is transparent around a rounded surface, so the panel reads as a solid object against the desktop.

**The Hairline Rule.** Separation comes from a 1px border or a single lightness step, never from `box-shadow`, blur or glow.

## Shapes

Radii nest from outside in: the surface is 14px, the Pill 6px, cards and the Pause button 4px, and inline action hovers and the PAUSED chip 3px. Borders are always 1px. Glyphs are typographic (×, ▾, ●) rather than icon-font or image assets.

## Components

**Entry card.** The workhorse: a flat, click-anywhere slip. It has a card fill, a 1px hairline, a 4px radius and 7×9px padding. On hover the fill steps up and the border strengthens. A click (or Enter/Space when focused) triggers Copy-back, and "Copied!" appears inline at the right without moving anything. Pin/Unpin and × are quiet trailing actions. Pin is insensitive at the Pin Limit.

**Pin card.** The Entry card with a Pin Steel fill and border plus a PIN badge, with a brighter steel on hover.

**Header.** The title, Entry count and, while paused, the PAUSED chip on the left. The collapse ▾ and Pause button sit on the right. The whole row is a drag handle.

**Pause button.** The one bordered button: a card fill, a strong hairline, a 4px radius and 1×8px padding. Its label swaps between Pause and Resume.

**Action button.** Transparent, borderless and Muted Ink. On hover it gets a 3px-radius chip and strong ink. Used for Pin/Unpin, ×, collapse and Clear All. The × hover turns Delete Red.

**Footer.** The Notice text on the left in Notice Amber, and Clear All on the right (insensitive when there are no Entries).

**Pill (signature).** The collapsed HUD: a 96×34px card-fill lozenge with a 6px radius, a glyph, a monospace bold count and an amber ● when paused. A click expands it, and a drag past a threshold moves it, so clicking and dragging never mix.

## Do's and Don'ts

### Do:
- **Do** keep color for state: Pin Steel, Pause Amber, Copied Green, and Delete Red on hover only.
- **Do** add every new color to both `DARK_THEME_CSS` and `LIGHT_THEME_CSS` as a tuned pair.
- **Do** set Entry text in `monospace` at 12px and clamp it to 2 lines.
- **Do** show confirmation in place (the inline "Copied!") instead of moving or reordering cards.
- **Do** use Glossary terms in UI copy: Entry, Pin, Recents, Pause, Clear All.
- **Do** stay within GTK 3 CSS, which has no CSS variables, grid or transforms.

### Don't:
- **Don't** add `box-shadow`, blur, glass effects, glows or gradients.
- **Don't** add brand-colored surfaces or decorative accents.
- **Don't** add search bars, tabs, timestamps, thumbnails or scrolling lists. Clip5 is not a history manager.
- **Don't** add emoji or playful illustration. The Pill's current 📋 glyph is a known exception and a candidate to replace with the symbolic icon `data/io.github.basemnassar11.Clip5-symbolic.svg`.
- **Don't** grow the panel past 380px or its fixed limits of five Pins and five Recents.
