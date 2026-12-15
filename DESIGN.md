---
name: Clip5
description: A hotel key board for the clipboard: ten numbered hooks, five Pins and five Recents, at the edge of a GNOME desktop.
colors:
  # Dark scheme (default when the desktop gives no preference)
  ground-dark: "#1f1d1a"
  board-dark: "#24221f"
  hover-dark: "#2c2925"
  rule-dark: "#2e2b27"
  edge-dark: "#3a3631"
  control-dark: "#2f2b27"
  control-edge-dark: "#474139"
  ink-dark: "#efe9df"
  muted-dark: "#a59d90"
  faint-dark: "#968e80"
  hollow-dark: "#6e665a"
  brass-dark: "#c8a15a"
  on-brass-dark: "#1f1d1a"
  fob-dark: "#6fb39c"
  taken-dark: "#262a20"
  copied-dark: "#9ccf8f"
  pause-dark: "#f0b84a"
  pause-ground-dark: "#43361a"
  delete-dark: "#ff8a7a"
  ground-light: "#f7f3ec"
  board-light: "#f0eadf"
  hover-light: "#e8e0d2"
  rule-light: "#e4dccd"
  edge-light: "#d3c9b7"
  control-light: "#fffcf6"
  control-edge-light: "#c9bea9"
  ink-light: "#1f1d1a"
  muted-light: "#5b5449"
  faint-light: "#6b6357"
  hollow-light: "#958a75"
  brass-light: "#7a5819"
  on-brass-light: "#fffaf0"
  fob-light: "#2c7560"
  taken-light: "#e9eedb"
  copied-light: "#166a2e"
  pause-light: "#7a5200"
  pause-ground-light: "#f6e2b0"
  delete-light: "#9a2a1d"
typography:
  title:
    fontFamily: "system-ui (GTK default)"
    fontSize: "8.25pt"
    fontWeight: 700
  count:
    fontFamily: "system-ui (GTK default)"
    fontSize: "8.25pt"
    fontWeight: 400
    fontFeature: "tnum"
  section:
    fontFamily: "system-ui (GTK default)"
    fontSize: "7.5pt"
    fontWeight: 700
    letterSpacing: "0.08em"
  section-fill:
    fontFamily: "system-ui (GTK default)"
    fontSize: "7.5pt"
    fontWeight: 400
    fontFeature: "tnum"
  plate:
    fontFamily: "system-ui (GTK default)"
    fontSize: "9.75pt"
    fontWeight: 700
    fontFeature: "tnum"
  entry:
    fontFamily: "desktop monospace (org.gnome.desktop.interface monospace-font-name), then monospace"
    fontSize: "9pt"
    fontWeight: 400
  hook-label:
    fontFamily: "system-ui (GTK default)"
    fontSize: "8.25pt"
    fontWeight: 400
  control:
    fontFamily: "system-ui (GTK default)"
    fontSize: "8.25pt"
    fontWeight: 600
  confirmation:
    fontFamily: "system-ui (GTK default)"
    fontSize: "8.25pt"
    fontWeight: 700
  badge:
    fontFamily: "system-ui (GTK default)"
    fontSize: "7.5pt"
    fontWeight: 700
    letterSpacing: "0.08em"
rounded:
  indicator: "3px"
  plate: "4px"
  action: "4px"
  control: "5px"
  pill: "8px"
  surface: "10px"
spacing:
  hairline: "1px"
  xs: "4px"
  sm: "8px"
  md: "12px"
  edge: "16px"
components:
  surface:
    backgroundColor: "{colors.ground-dark}"
    textColor: "{colors.ink-dark}"
    rounded: "{rounded.surface}"
    width: "380px"
  hook-row:
    backgroundColor: "{colors.ground-dark}"
    textColor: "{colors.ink-dark}"
    typography: "{typography.entry}"
    height: "44px"
  hook-row-alternate:
    backgroundColor: "{colors.board-dark}"
  hook-row-hover:
    backgroundColor: "{colors.hover-dark}"
  hook-row-taken:
    backgroundColor: "{colors.taken-dark}"
  plate-recent:
    textColor: "{colors.brass-dark}"
    typography: "{typography.plate}"
    rounded: "{rounded.plate}"
    size: "24px"
  plate-pin:
    backgroundColor: "{colors.brass-dark}"
    textColor: "{colors.on-brass-dark}"
    typography: "{typography.plate}"
    rounded: "{rounded.plate}"
    size: "24px"
  plate-empty:
    textColor: "{colors.faint-dark}"
    typography: "{typography.plate}"
    rounded: "{rounded.plate}"
    size: "24px"
  plate-taken:
    backgroundColor: "{colors.ink-dark}"
    textColor: "{colors.ground-dark}"
    typography: "{typography.plate}"
    rounded: "{rounded.plate}"
    size: "24px"
  action-button:
    textColor: "{colors.faint-dark}"
    typography: "{typography.control}"
    rounded: "{rounded.action}"
    padding: "0 4px"
    size: "22px"
  action-button-hover:
    backgroundColor: "{colors.edge-dark}"
    textColor: "{colors.ink-dark}"
  pause-button:
    backgroundColor: "{colors.control-dark}"
    textColor: "{colors.ink-dark}"
    typography: "{typography.control}"
    rounded: "{rounded.control}"
    padding: "2px 8px"
    width: "64px"
  pause-button-hover:
    backgroundColor: "{colors.hover-dark}"
  paused-indicator:
    backgroundColor: "{colors.pause-ground-dark}"
    textColor: "{colors.pause-dark}"
    typography: "{typography.badge}"
    rounded: "{rounded.indicator}"
    padding: "1px 6px"
  pill:
    backgroundColor: "{colors.ground-dark}"
    textColor: "{colors.muted-dark}"
    rounded: "{rounded.pill}"
    width: "96px"
    height: "34px"
  pill-hover:
    backgroundColor: "{colors.hover-dark}"
---

# Design System: Clip5

## Overview

**Creative North Star: "The Key Rack"**

Clip5 is a hotel key board mounted at the edge of the desktop: ten numbered hooks, five reserved for Pins and five that roll as Recents. You see at a glance which hooks hold a key, click the whole row to take one, and watch its plate invert to ink while "Copied!" appears in the rail. Every hook is always drawn, so the five-and-five limit is visible structure, not a rule you have to remember.

The material is warm graphite (warm bone in light mode) with warm off-white ink. The only chroma at rest is brass, and brass belongs to the hook numerals alone. Every other hue reports one state: patina teal for a pinned key, green for Copied!, amber for Pause, red for the moment before a delete. Pause and Notices never recolor the rack. Rows are separated by alternating board fills and 1px rules, not by boxes. Both schemes are hand-tuned pairs filled into one template in `clip5/theme_css.py` and switch live with GNOME's color-scheme.

Rejected directions: the category default of a dark rounded card list that hides its limits, glass or blurred overlays, gradients and shadows, colorful branding, and busy history-manager chrome (search, tabs, timestamps, thumbnails).

**Key Characteristics:**
- Ten hooks always drawn: Pins above Recents, each section numbered 1 to 5, with an "n / 5" fill count in its label row.
- Brass for numerals only; every other hue speaks for exactly one state.
- Flat: alternating row fills and 1px rules, no card boxes, no shadows, gradients or glass.
- Nothing moves under the pointer: fixed row heights, a fixed-width action rail, a fixed-width Pause button.
- Monospace Entries clamped to 2 lines, system fonts only, native symbolic icons.
- A fixed 380px width, so the panel never scrolls.

## Colors

A warm graphite and bone neutral ramp carries the rack, brass marks its numerals, and four small state hues speak only when something is true.

### Primary
- **Hook Brass** (dark `#c8a15a`, light `#7a5819`): the numeral plates and nothing else. Recents wear it as a 1px outline with a brass numeral; Pins fill the plate with it and set the numeral in **On-Brass Ink** (`#1f1d1a` / `#fffaf0`).

### Secondary
- **Patina Fob** (dark `#6fb39c`, light `#2c7560`): Pins and nothing else: the PINS section label, the pin icon while the Entry is pinned, and any pin icon under the pointer.
- **Copied Green** (dark `#9ccf8f`, light `#166a2e`): the inline "Copied!" in the action rail.
- **Pause Amber** (dark `#f0b84a` on `#43361a`, light `#7a5200` on `#f6e2b0`): the PAUSED indicator in the header and the pause icon in the Pill.
- **Delete Red** (dark `#ff8a7a`, light `#9a2a1d`): the close icon and Clear All, on hover only. The light value is dark enough for Clear All's text on the Edge hover fill (4.7:1).

### Neutral
- **Warm Graphite Ground** (`#1f1d1a`) / **Warm Bone Ground** (`#f7f3ec`): the HUD body and the odd rows.
- **Board Stripe** (`#24221f` / `#f0eadf`): every even row, one step off the ground.
- **Hover Plank** (`#2c2925` / `#e8e0d2`): row, Pause button and Pill hover fill.
- **Rack Rule** (`#2e2b27` / `#e4dccd`): the 1px gaps and edges between hooks.
- **Edge** (`#3a3631` / `#d3c9b7`): the window and Pill border, separators and action hover fill.
- **Control Fill** (`#2f2b27` / `#fffcf6`) and **Control Edge** (`#474139` / `#c9bea9`): the Pause button, the one bordered control.
- **Taken Moss** (`#262a20` / `#e9eedb`): the fill of the row just taken, with Copied!
- **Off-White Ink** (`#efe9df`) / **Graphite Ink** (`#1f1d1a`): Entry text, Notices, hover ink.
- **Muted Ink** (`#a59d90` / `#5b5449`), **Faint Ink** (`#968e80` / `#6b6357`) and **Hollow** (`#6e665a` / `#958a75`): the title and the RECENTS label, secondary text and icons, and disabled controls plus the empty plate's dashed border.

### Named Rules
**The Brass Numeral Rule.** Brass appears only on hook numerals. If brass is on anything that is not a number on a plate, it is wrong.

**The One Hue, One State Rule.** Teal means Pinned, green means Copied!, amber means Paused, red means about to delete. A hue never reports a second state, and no state borrows another's hue.

**The Still Rack Rule.** Pause and Notices never recolor the rack. Pause shows in the header indicator and the Pill icon; a Notice is plain ink text in the footer.

**The Paired Scheme Rule.** Every color is a named role with a hand-tuned dark and light value, filled into one template. Add a role to both palettes or to neither; an assert enforces it.

## Typography

**UI font:** the GTK system font (Ubuntu or Cantarell by default), inherited and never bundled. Small, so the Entries stay the loudest text.
**Entry font:** the desktop's own monospace font (GNOME's `monospace-font-name`, such as Ubuntu Sans Mono), read live and falling back to `monospace`, so commands, tokens, IDs and paths keep their exact shape in the face the user chose.
**Units:** every size is in pt, which GTK scales with GNOME's Large Text setting; px would stay fixed. At the default 96 dpi the scale is exactly 10, 11, 12 and 13px (7.5, 8.25, 9 and 9.75pt), the px values used below. Under Large Text a two-line Entry grows past the 44px row minimum while one-line rows keep it; the rack still never moves under the pointer.
**Tracking:** the uppercase 10px roles (Section, Badge) carry 0.08em letter-spacing so the small caps don't clot.

### Hierarchy
- **Plate** (700, 13px, tabular numerals): the hook numeral inside its 24px plate.
- **Entry** (desktop monospace 400, 12px): row text, wrapped to 2 lines at 36 characters then ellipsized; the tooltip carries the full text. A multi-line Entry previews as its first two non-blank lines (dedented, tabs as 4 spaces) joined in one paragraph, with " …" when more lines follow; a first line long enough to wrap shows alone. The preview is cut at 400 characters, so a 64 KB Entry costs no more to lay out than a short one.
- **Title** (700, 11px, Muted Ink): the "Clip5" label in the header, beside the **Count** (400, 11px, tabular, Faint Ink) such as "8 entries".
- **Section** (700, 10px, uppercase, 0.08em tracking; PINS in Patina Fob, RECENTS in Muted Ink): "PINS" and "RECENTS", with the **Section fill** (10px, tabular, Faint Ink) "4 / 5" at the right.
- **Control** (600, 11px): Pause, Resume, Clear All.
- **Hook label** (400, 11px, Faint Ink): only the first-run hint "Copy any text and it lands here" on the first Recents hook; other empty hooks carry no text.
- **Confirmation** (700, 11px, Copied Green): "Copied!".
- **Badge** (700, 10px, 0.08em tracking): PAUSED.
- **Notice** (600, 11px, Off-White Ink, ellipsized): short footer messages, "Pin limit reached" or "Copy failed, click the Entry to try again", shown for 3 seconds so an error can be read.

## Layout

The window is a fixed 380px wide, opening at the bottom-right of the workarea 16px from the edges and draggable anywhere by the header or the Pill. One vertical stack: header, separator, Pins label, five hooks, Recents label, five hooks, separator, footer. The panel keeps one height because empty hooks are always drawn.

Spacing runs on a 4px scale (4, 8, 12). One 12px inset is the HUD's left edge: the title, section labels, plates and Notice all start on it. Every hook row is 44px high: a plate column of 44px (24px plate, 12px before it, 8px after it so the numeral sits close to its Entry), the Entry text (6px top and bottom margin), and a 56px action rail with 8px end margin. Rows sit 1px apart so the Rack Rule shows through as the divider. Header and footer carry 8px top and bottom; section labels carry 12px above and 4px below, so each label binds to its hooks. The whole row is the click target for Copy-back, and Enter or Space does the same when focused. Tab stops on each Entry row, not on its rail, so a focused row takes P to pin or unpin and Delete to remove (its accessible description says so). When the rows rebuild, focus stays at the same hook in the section, or the last Entry left.

## Elevation & Depth

Flat. There are no shadows, gradients, blur or glass anywhere, and `box-shadow`, `text-shadow` and icon shadows are explicitly cleared on buttons. Depth is tonal and linear: ground, then Board Stripe on even rows, then Hover Plank under the pointer, then Taken Moss for the row just taken. A 1px Edge border outlines the window.

**Shadow Vocabulary:** none.

**The Rule and Stripe Rule.** Rows are separated by alternating fills and 1px rules, never by card boxes, borders per row, shadows or gaps of the desktop showing through.

## Shapes

Small, even radii: the plate and action buttons 4px, the Pause button 5px, the PAUSED indicator 3px, the Pill 8px. When the compositor allows transparency the surface is a 10px-radius object inside a transparent window; the opaque fallback is square-cornered with a 1px edge. Rows themselves are square. Borders are always 1px. Icons are native GTK symbolic icons (`view-pin-symbolic`, `window-close-symbolic`, `pan-down-symbolic`, `edit-paste-symbolic`, `media-playback-pause-symbolic`), never custom glyphs or images.

## Components

**Hook row (Entry).** A flat, click-anywhere slot: plate, monospace Entry, action rail. Odd rows sit on Warm Graphite Ground, even rows on Board Stripe (44px, no border). Hover steps the fill to Hover Plank. Focus draws a 1px Muted Ink outline inset 2px. Click swaps the rail's actions for "Copied!" (crossfade, 150ms), tints the row Taken Moss and inverts the plate to an Off-White Ink fill with a ground-colored numeral, for 0.9 seconds.

**Numeral plate.** A 24px square with a 4px radius and a tabular 13px numeral. **Pin** is brass-filled with On-Brass Ink. **Recent** is a 1px brass outline with a brass numeral. **Empty** is a 1px dashed Hollow outline with a Faint Ink numeral. **Taken** inverts to ink.

**Empty hook.** A hollow row: a dashed plate and no text, same 44px height, so a free slot reads as a free slot without repeating a word nine times. The first Recents hook shows the first-run hint when nothing has been captured, so the hint is the only text in an empty rack.

**Action rail.** A fixed 56px stack holding the pin and close icon buttons (22px minimum, 4px radius, Faint Ink). Hover fills with Edge and lifts the ink to Off-White Ink. The pin icon turns Patina Fob while the Entry is pinned and under the pointer; at the Pin Limit it is insensitive and turns Hollow. The close icon turns Delete Red on hover only. Every action shows its hue on hover, before it is pressed.

**Header.** The "Clip5" title and Count on the left, the PAUSED indicator when paused, then the collapse icon and the Pause button on the right. The whole row is a drag handle.

**Pause button.** The one bordered control: Control Fill, 1px Control Edge, 5px radius, 2px by 8px padding, fixed 64px wide so "Pause" and "Resume" never shift the header. Hover moves to Hover Plank with a Muted Ink border.

**PAUSED indicator.** A 3px-radius chip in Pause Amber on its tinted ground, 10px bold, shown only while paused.

**Section label.** Uppercase 10px label (PINS in Patina Fob, so the section and its pin icons read as one; RECENTS in Muted Ink) with its "n / 5" fill count aligned right, so how many hooks hold a key is visible as a number as well as by the plates.

**Footer.** The Notice (plain ink, never recolored) on the left and Clear All on the right (Muted Ink, Delete Red on hover; insensitive when no Entries exist).

**Pill (signature).** The collapsed HUD: a 96 by 34px Warm Graphite Ground lozenge, 1px Edge border, 8px radius, hover to Hover Plank. It holds the paste icon in Muted Ink, the Entry count on a small plate, and a Pause Amber pause icon while paused. A click expands it; a drag past 4px moves it.

## Do's and Don'ts

### Do:
- **Do** reserve Hook Brass (`#c8a15a` / `#7a5819`) for hook numerals and keep Pins brass-filled, Recents brass-outlined and empty hooks dashed and hollow.
- **Do** let each state keep its own hue: Patina Fob for Pin, Copied Green for Copied!, Pause Amber for Pause, Delete Red on delete and Clear All hover only.
- **Do** add every new color to both `DARK` and `LIGHT` in `clip5/theme_css.py` as a named role with a tuned pair.
- **Do** keep all ten hooks drawn at 44px, with the action rail at 56px and the Pause button at 64px, so nothing moves under the pointer.
- **Do** separate rows with alternating fills and 1px rules.
- **Do** set Entry text in `monospace` 12px clamped to 2 lines, and show confirmation in place with "Copied!" in the rail.
- **Do** use native symbolic icons and the GTK system font.
- **Do** use Glossary terms in UI copy: Entry, Pin, Recents, Pause, Clear All, Notice, Copy-back.
- **Do** stay within GTK 3 CSS: no variables, grid or transforms; the palette dict fills the template.

### Don't:
- **Don't** put brass on anything that is not a hook numeral.
- **Don't** recolor the rack for Pause or Notices.
- **Don't** wrap rows in card boxes, or add `box-shadow`, blur, glass, glows or gradients.
- **Don't** let a row, rail or header change size on hover, click or state change.
- **Don't** add search bars, tabs, timestamps, thumbnails or scrolling lists. Clip5 is not a history manager.
- **Don't** raise the five Pins or five Recents limits in the layout, or hide empty hooks.
- **Don't** bundle fonts or draw custom icon glyphs.
