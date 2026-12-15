"""The theme reaches every widget it styles, and its type follows GNOME text scaling."""

import re

import pytest

pytest.importorskip("gi")

import gi  # noqa: E402

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, Gtk  # noqa: E402

from clip5.hud import HudView  # noqa: E402
from clip5.models import Entry, HUDState  # noqa: E402
from clip5.theme import ThemeController  # noqa: E402
from clip5.theme_css import DARK, DARK_THEME_CSS, LIGHT, LIGHT_THEME_CSS  # noqa: E402


def _hud_window(state: HUDState) -> tuple[Gtk.Window, HudView]:
    window = Gtk.Window()
    window.get_style_context().add_class("clip5-hud")
    view = HudView(object())
    window.add(view)
    view.render(state)
    return window, view


def test_the_theme_styles_the_rows_not_only_the_window() -> None:
    window, view = _hud_window(HUDState())
    theme = ThemeController(window)
    theme.start()
    try:
        ground = Gdk.RGBA()
        ground.parse((DARK if theme.is_dark else LIGHT)["ground"])
        row = view._pins_box.get_children()[0]
        background = row.get_style_context().get_property("background-color", Gtk.StateFlags.NORMAL)
        assert background.equal(ground)
    finally:
        theme.stop()
        Gtk.StyleContext.remove_provider_for_screen(window.get_screen(), theme._provider)
        window.destroy()


def test_the_collapsed_pill_shows_its_count() -> None:
    window, view = _hud_window(HUDState(pins=(Entry("a", 0.0),), collapsed=True))
    window.show_all()  # the app's path: the Pill is no_show_all, so this never reaches it
    try:
        count = view._pill._count_label
        assert view._pill.get_visible()
        assert count.get_visible()
        assert count.get_text() == "1"
    finally:
        window.destroy()


@pytest.mark.parametrize("css", [DARK_THEME_CSS, LIGHT_THEME_CSS], ids=["dark", "light"])
def test_font_sizes_scale_with_gnome_large_text(css: bytes) -> None:
    # GTK scales pt with text-scaling-factor and leaves px fixed.
    assert not re.search(rb"font-size:\s*[\d.]+px", css)
