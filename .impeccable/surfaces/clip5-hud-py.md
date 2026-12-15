---
version: 1
slug: "clip5-hud-py"
primary_target: "clip5/hud.py"
related_targets: ["clip5/hud_card.py","clip5/hud_pill.py","clip5/theme.py"]
---

# Clip5 HUD (expanded HUD, Pill, states)

Mode: Operate. Scope: full visual redesign of the HUD in `clip5/hud*.py` and `clip5/theme.py`; behaviour, copy and limits unchanged.
Audience and job: developers on Ubuntu GNOME keep the HUD expanded at a screen edge and glance at it between tasks to Copy-back one of ten Entries.
Proof: the five-and-five limit is visible as structure; full, empty and just-taken slots read in one glance.
Constraints: GTK 3.24 CSS, system fonts only, monospace Entries clamped to 2 lines, 380px width, follows GNOME dark/light, native symbolic icons.
Resolved open decisions: Pause keeps amber on its indicator only; all ten hooks always drawn; no star glyph, the Pin action uses the native pin icon tinted teal when pinned.

## Direction contract

- **THESIS:** Clip5 is a hotel key board: ten numbered hooks, five reserved (Pins) and five rolling (Recents), and you see at a glance which hold a key. It refuses the category default of a dark rounded card list that hides its limits.
- **OWN-WORLD:** Warm graphite ground (light: warm bone), warm off-white ink, brass reserved for slot numeral plates, a patina-teal fob for Pin state, green only for Copied!, amber only for Pause, red only on delete hover. Rows separated by alternating board fills and one-pixel rules, no card boxes. Plates: 24px rounded squares, filled brass for Pins, brass outline for Recents, dashed hollow for empty hooks.
- **STORY:** The visitor sees which hooks are full, clicks a row, watches its plate invert to ink with "Copied!" in the action rail, and pastes; they pin, unpin, delete, pause or clear without anything moving under the pointer.
- **FIRST VIEWPORT:** 380px panel: quiet header (Clip5 label, count, Pause, collapse icon); Pins label with "n / 5"; five hook rows (44px plate column on the shared 12px inset, Entry text, 56px action rail with pin and delete icons); Recents label with "n / 5"; five hook rows; footer with Notice and Clear All. Click target is the whole row.
- **FORM:** Key Rack, position 3 of seven grounded directions, seed:a51bede723bc3ac3.
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
