"""The Key Rack: ten hooks always drawn, and both stylesheets load in GTK."""

import pytest

pytest.importorskip("gi")

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")

from gi.repository import Gtk  # noqa: E402

from clip5.hud import FIRST_RUN_LABEL, HudView  # noqa: E402
from clip5.hud_card import EmptyHook, EntryCard  # noqa: E402
from clip5.models import Entry, HUDState  # noqa: E402
from clip5.theme_css import DARK_THEME_CSS, LIGHT_THEME_CSS  # noqa: E402


@pytest.mark.parametrize("css", [DARK_THEME_CSS, LIGHT_THEME_CSS])
def test_stylesheet_loads(css: bytes) -> None:
    Gtk.CssProvider().load_from_data(css)


def test_every_section_always_draws_five_numbered_hooks() -> None:
    view = HudView(object())
    view.render(HUDState(pins=(Entry("pinned", 0.0),), recents=(Entry("a", 0.0), Entry("b", 0.0))))

    pins = view._pins_box.get_children()
    recents = view._recents_box.get_children()

    assert [type(row) for row in pins] == [EntryCard] + [EmptyHook] * 4
    assert [type(row) for row in recents] == [EntryCard] * 2 + [EmptyHook] * 3
    assert [row.key[0] for row in recents] == [1, 2, 3, 4, 5]


def test_first_run_hint_sits_on_the_first_recents_hook_only_when_empty() -> None:
    view = HudView(object())
    view.render(HUDState())
    assert view._recents_box.get_children()[0].key == (1, FIRST_RUN_LABEL)

    view.render(HUDState(pins=(Entry("pinned", 0.0),)))
    assert view._recents_box.get_children()[0].key[1] != FIRST_RUN_LABEL


def test_stylesheet_uses_the_desktop_monospace_family() -> None:
    from clip5.theme_css import DARK, stylesheet

    css = stylesheet(DARK, 'Ubuntu Sans Mono"; }')
    assert b'font-family: "Ubuntu Sans Mono; }", monospace;' in css
    Gtk.CssProvider().load_from_data(css)


def test_a_focused_card_has_keys_for_its_rail_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from gi.repository import Gdk

    import clip5.hud_card as hud_card
    from clip5.hud_presentation import CardView

    monkeypatch.setattr(hud_card, "defer", lambda action: action())
    calls: list[tuple[str, str]] = []

    class Controller:
        def copy_back(self, text: str) -> None:
            calls.append(("copy", text))

        def delete(self, text: str) -> None:
            calls.append(("delete", text))

        def pin(self, text: str) -> None:
            calls.append(("pin", text))

    card = EntryCard(1, CardView("abc", False, True, "Pin this entry"), Controller())
    for keyval in (Gdk.KEY_Return, Gdk.KEY_p, Gdk.KEY_Delete):
        assert card._on_key_press(card, SimpleNamespace(keyval=keyval))
    assert not card._on_key_press(card, SimpleNamespace(keyval=Gdk.KEY_x))
    assert calls == [("copy", "abc"), ("pin", "abc"), ("delete", "abc")]


def test_focus_stays_in_the_section_when_its_cards_are_rebuilt() -> None:
    window = Gtk.Window()
    view = HudView(object())
    window.add(view)
    view.render(HUDState(recents=(Entry("a", 0.0), Entry("b", 0.0))))
    view._recents_box.get_children()[1].grab_focus()

    view.render(HUDState(recents=(Entry("a", 0.0),)))  # "b" was deleted

    assert view._recents_box.get_children()[0].is_focus()
    window.destroy()
