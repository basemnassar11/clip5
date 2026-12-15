"""The Key Rack stylesheet: one GTK 3 CSS template and its dark and light palettes.

GTK 3 CSS has no variables, so the template is filled from a palette per scheme.
Every color is a hand-tuned pair, and every hue reports state: brass belongs to
the hook numerals alone, teal to Pins, green to Copied!, amber to Pause and red
to deleting. An action button shows its hue on hover, before it is pressed.

Sizes are in pt, not px: GTK scales pt with GNOME's text-scaling-factor (Large
Text), and leaves px fixed. At the default 96 dpi, 7.5 / 8.25 / 9 / 9.75pt are
exactly 10 / 11 / 12 / 13px. Entries use the desktop's own monospace family.
"""

from __future__ import annotations

_TEMPLATE = """
window.clip5-hud {
    background-color: %(ground)s;
    background-image: none;
    border: 1px solid %(edge)s;
    border-radius: 0;
    color: %(ink)s;
}

window.clip5-hud.clip5-transparent {
    background-color: transparent;
    background-image: none;
    border: none;
}

window.clip5-hud .clip5-surface {
    background-color: %(ground)s;
    border: 1px solid %(edge)s;
    border-radius: 10px;
}

window.clip5-hud .clip5-title {
    color: %(muted)s;
    font-size: 8.25pt;
    font-weight: 700;
}

window.clip5-hud .clip5-count {
    color: %(faint)s;
    font-size: 8.25pt;
    font-feature-settings: "tnum";
}

window.clip5-hud .clip5-section {
    color: %(muted)s;
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 0.08em;
}

window.clip5-hud .clip5-section-pins {
    color: %(fob)s;
}

window.clip5-hud .clip5-section-fill {
    color: %(faint)s;
    font-size: 7.5pt;
    font-feature-settings: "tnum";
}

window.clip5-hud .clip5-hooks {
    background-color: %(rule)s;
    border-top: 1px solid %(rule)s;
    border-bottom: 1px solid %(rule)s;
}

window.clip5-hud .clip5-row {
    background-color: %(ground)s;
}

window.clip5-hud .clip5-hooks > .clip5-row:nth-child(even) {
    background-color: %(board)s;
}

window.clip5-hud .clip5-card:hover,
window.clip5-hud .clip5-hooks > .clip5-card:nth-child(even):hover {
    background-color: %(hover)s;
}

window.clip5-hud .clip5-card:focus,
window.clip5-hud .clip5-action:focus,
window.clip5-hud .clip5-pause-button:focus {
    outline-color: %(muted)s;
    outline-style: solid;
    outline-width: 1px;
    outline-offset: -2px;
}

window.clip5-hud .clip5-plate {
    border: 1px solid %(brass)s;
    border-radius: 4px;
    color: %(brass)s;
    font-size: 9.75pt;
    font-weight: 700;
    font-feature-settings: "tnum";
}

window.clip5-hud .clip5-pin .clip5-plate {
    background-color: %(brass)s;
    color: %(on_brass)s;
}

window.clip5-hud .clip5-hook-empty .clip5-plate {
    border-style: dashed;
    border-color: %(hollow)s;
    color: %(faint)s;
}

window.clip5-hud .clip5-hook-label {
    color: %(faint)s;
    font-size: 8.25pt;
}

window.clip5-hud .clip5-card-text {
    font-family: %(mono)s;
    font-size: 9pt;
    color: %(ink)s;
}

window.clip5-hud .clip5-card.clip5-taken,
window.clip5-hud .clip5-hooks > .clip5-card.clip5-taken:nth-child(even) {
    background-color: %(taken)s;
}

window.clip5-hud .clip5-taken .clip5-plate,
window.clip5-hud .clip5-pin.clip5-taken .clip5-plate {
    background-color: %(ink)s;
    border-color: %(ink)s;
    color: %(ground)s;
}

window.clip5-hud .clip5-copied {
    color: %(copied)s;
    font-size: 8.25pt;
    font-weight: 700;
}

window.clip5-hud .clip5-action {
    background-color: transparent;
    background-image: none;
    border: none;
    border-radius: 4px;
    box-shadow: none;
    color: %(faint)s;
    font-size: 8.25pt;
    font-weight: 600;
    min-height: 22px;
    min-width: 22px;
    padding: 0 4px;
    text-shadow: none;
    -gtk-icon-shadow: none;
}

window.clip5-hud .clip5-action:hover {
    background-color: %(edge)s;
    color: %(ink)s;
}

window.clip5-hud .clip5-action:disabled {
    color: %(hollow)s;
}

window.clip5-hud .clip5-pin .clip5-pin-toggle {
    color: %(fob)s;
}

window.clip5-hud .clip5-pin-toggle:hover,
window.clip5-hud .clip5-pin .clip5-pin-toggle:hover {
    color: %(fob)s;
}

window.clip5-hud .clip5-delete:hover,
window.clip5-hud .clip5-clear:hover {
    color: %(delete)s;
}

window.clip5-hud .clip5-pause-button {
    background-color: %(control)s;
    background-image: none;
    border: 1px solid %(control_edge)s;
    border-radius: 5px;
    box-shadow: none;
    color: %(ink)s;
    font-size: 8.25pt;
    font-weight: 600;
    min-height: 0;
    padding: 2px 8px;
    text-shadow: none;
}

window.clip5-hud .clip5-pause-button:hover {
    background-color: %(hover)s;
    border-color: %(muted)s;
}

window.clip5-hud .clip5-clear {
    padding: 2px 8px;
    color: %(muted)s;
}

window.clip5-hud .clip5-paused-indicator {
    background-color: %(pause_ground)s;
    border-radius: 3px;
    color: %(pause)s;
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 0.08em;
    padding: 1px 6px;
}

window.clip5-hud .clip5-notice {
    color: %(ink)s;
    font-size: 8.25pt;
    font-weight: 600;
}

window.clip5-hud .clip5-pill {
    background-color: %(ground)s;
    border: 1px solid %(edge)s;
    border-radius: 8px;
}

window.clip5-hud .clip5-pill:hover {
    background-color: %(hover)s;
    border-color: %(control_edge)s;
}

window.clip5-hud .clip5-pill-glyph {
    color: %(muted)s;
}

window.clip5-hud .clip5-pill-paused {
    color: %(pause)s;
}

window.clip5-hud separator {
    background-color: %(edge)s;
    min-height: 1px;
}
"""

DARK = {
    "ground": "#1f1d1a",
    "board": "#24221f",
    "hover": "#2c2925",
    "rule": "#2e2b27",
    "edge": "#3a3631",
    "control": "#2f2b27",
    "control_edge": "#474139",
    "ink": "#efe9df",
    "muted": "#a59d90",
    "faint": "#968e80",
    "hollow": "#6e665a",
    "brass": "#c8a15a",
    "on_brass": "#1f1d1a",
    "fob": "#6fb39c",
    "taken": "#262a20",
    "copied": "#9ccf8f",
    "pause": "#f0b84a",
    "pause_ground": "#43361a",
    "delete": "#ff8a7a",
}

LIGHT = {
    "ground": "#f7f3ec",
    "board": "#f0eadf",
    "hover": "#e8e0d2",
    "rule": "#e4dccd",
    "edge": "#d3c9b7",
    "control": "#fffcf6",
    "control_edge": "#c9bea9",
    "ink": "#1f1d1a",
    "muted": "#5b5449",
    "faint": "#6b6357",
    "hollow": "#958a75",
    "brass": "#7a5819",
    "on_brass": "#fffaf0",
    "fob": "#2c7560",
    "taken": "#e9eedb",
    "copied": "#166a2e",
    "pause": "#7a5200",
    "pause_ground": "#f6e2b0",
    "delete": "#9a2a1d",
}

assert DARK.keys() == LIGHT.keys(), "every color needs a dark and a light value"



def stylesheet(palette: dict[str, str], mono_family: str = "") -> bytes:
    """Fill the template with a palette and the desktop monospace family."""
    family = mono_family.replace("\\", "").replace('"', "")
    mono = f'"{family}", monospace' if family else "monospace"
    return (_TEMPLATE % {**palette, "mono": mono}).encode()


DARK_THEME_CSS = stylesheet(DARK)
LIGHT_THEME_CSS = stylesheet(LIGHT)
