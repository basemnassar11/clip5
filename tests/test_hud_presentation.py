"""HUD presentation tables: the controller snapshot in, what the HUD shows out.

No display is involved; the GTK widgets only apply this description.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clip5.hud_presentation import exceeds_drag_threshold, present
from clip5.models import Entry, HUDState
from conftest import ControllerHarness


def capture(harness: ControllerHarness, *texts: str) -> None:
    for text in texts:
        harness.clock.advance(1.0)
        harness.monitor.emit(text)


def shown(harness: ControllerHarness):
    return present(harness.controller.snapshot())


def pin_five(harness: ControllerHarness) -> list[str]:
    texts = [f"pin {n}" for n in range(5)]
    for text in texts:
        capture(harness, text)
        assert harness.controller.pin(text)
    return texts


def test_five_pins_disable_pin_on_recents_with_a_notice(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    pin_five(harness)
    capture(harness, "recent")

    card = shown(harness).recents[0]

    assert card.pin_enabled is False
    assert card.pin_tooltip == "Pin limit reached"
    assert card.pin_tooltip == "Pin limit reached"


@pytest.mark.parametrize("action", ["delete", "unpin"])
def test_removing_a_pin_re_enables_pin_on_every_recents_card(
    make_controller: Callable[..., ControllerHarness], action: str
) -> None:
    harness = make_controller()
    texts = pin_five(harness)
    capture(harness, "r1", "r2")
    assert not any(card.pin_enabled for card in shown(harness).recents)

    getattr(harness.controller, action)(texts[0])

    recents = shown(harness).recents
    assert recents and all(card.pin_enabled for card in recents)
    assert all(card.pin_tooltip == "Pin this entry" for card in recents)
    assert all(card.pin_tooltip == "Pin this entry" for card in recents)


def test_card_description_changes_when_only_the_pin_state_changes() -> None:
    # The HUD rebuilds a section's cards when any description differs.
    entry = Entry("a", 1.0)
    open_ = present(HUDState(recents=(entry,))).recents
    full = present(HUDState(recents=(entry,), pin_limit_reached=True)).recents

    assert open_ != full
    assert [c.text for c in open_] == [c.text for c in full]


def test_pinned_cards_offer_unpin_and_never_a_limit_notice() -> None:
    state = HUDState(pins=(Entry("p", 1.0, 2.0),), pin_limit_reached=True)

    card = present(state).pins[0]

    assert card.pinned is True
    assert card.pin_enabled is True
    assert card.pin_tooltip == "Unpin this entry"
    assert card.pin_tooltip == "Unpin this entry"


def test_copied_confirmation_is_on_the_copied_card_only() -> None:
    state = HUDState(
        pins=(Entry("p", 1.0, 2.0),),
        recents=(Entry("a", 1.0), Entry("b", 1.0)),
        copied_text="b",
    )

    shown_ = present(state)

    assert [c.confirmed for c in shown_.pins] == [False]
    assert [c.confirmed for c in shown_.recents] == [False, True]


def test_confirmation_alone_does_not_change_a_cards_description() -> None:
    # Copied! must not rebuild (destroy) the card that was just clicked.
    entry = Entry("a", 1.0)
    plain = present(HUDState(recents=(entry,))).recents
    copied = present(HUDState(recents=(entry,), copied_text="a")).recents

    assert plain == copied
    assert copied[0].confirmed is True


@pytest.mark.parametrize(
    ("count", "label", "empty", "clear"),
    [(0, "0 entries", True, False), (1, "1 entry", False, True), (3, "3 entries", False, True)],
)
def test_count_empty_state_and_clear_all(count: int, label: str, empty: bool, clear: bool) -> None:
    state = HUDState(recents=tuple(Entry(str(n), 1.0) for n in range(count)))

    shown_ = present(state)

    assert (shown_.count_label, shown_.empty, shown_.clear_enabled) == (label, empty, clear)


@pytest.mark.parametrize(
    ("paused", "label", "tooltip", "name"),
    [
        (False, "Pause", "Stop capturing new clipboard text", "Pause clipboard recording"),
        (True, "Resume", "Resume capturing clipboard text", "Resume clipboard recording"),
    ],
)
def test_pause_description(paused: bool, label: str, tooltip: str, name: str) -> None:
    shown_ = present(HUDState(paused=paused))

    assert shown_.paused is paused
    assert (shown_.pause_label, shown_.pause_tooltip, shown_.pause_name) == (label, tooltip, name)


def test_pill_count_and_accessible_name() -> None:
    one = present(HUDState(recents=(Entry("a", 1.0),)))
    paused = present(HUDState(recents=(Entry("a", 1.0), Entry("b", 1.0)), paused=True))

    assert one.pill_count == "1"
    assert one.pill_name == "Clip5, 1 entry, click to expand, drag to move"
    assert paused.pill_count == "2"
    assert paused.pill_name == "Clip5, 2 entries, recording paused, click to expand, drag to move"


def test_snapshot_notice_is_presented() -> None:
    assert present(HUDState()).notice is None
    assert present(HUDState(notice="Copy failed")).notice == "Copy failed"


@pytest.mark.parametrize(
    ("dx", "dy", "drags"),
    [(0, 0, False), (3, 0, False), (2, 2, False), (4, 0, True), (0, -4, True), (3, 3, True)],
)
def test_click_versus_drag_threshold(dx: float, dy: float, drags: bool) -> None:
    assert exceeds_drag_threshold(dx, dy) is drags


def test_collapsed_snapshot_shows_the_pill_and_hides_the_body() -> None:
    assert present(HUDState(collapsed=True)).collapsed is True
    assert present(HUDState()).collapsed is False


def test_default_state_matches_the_controller_starting_state(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    assert HUDState().visible is False
    assert harness.controller.snapshot().visible is HUDState().visible


def test_entry_preview_keeps_a_multiline_entry_to_one_paragraph() -> None:
    from clip5.hud_presentation import LINE_SEPARATOR, PREVIEW_MAX_CHARS, entry_preview

    assert entry_preview("\n\n\n    def main():\n        return 0\n\n") == f"def main():{LINE_SEPARATOR}    return 0"
    assert entry_preview("a\r\nb\tc") == f"a{LINE_SEPARATOR}b   c"
    assert entry_preview("one\ntwo\nthree") == f"one{LINE_SEPARATOR}two …"
    assert entry_preview("w" * 50 + "\nsecond") == "w" * 50 + " …"
    assert len(entry_preview("x " * 40_000)) == PREVIEW_MAX_CHARS
    assert entry_preview("x") == "x"
