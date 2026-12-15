"""HUD placement with plain rectangles: no display is involved."""

from __future__ import annotations

from clip5 import constants
from clip5.placement import Event, HudPlacement, Monitor, Outcome, Rect

PRIMARY = Monitor(Rect(0, 0, 1920, 1080), Rect(0, 0, 1920, 1040))
SECOND = Monitor(Rect(1920, 0, 1280, 1024), Rect(1920, 0, 1280, 1024))
BOTH = (PRIMARY, SECOND)
SIZE = (380, 300)
CORNER = (1920 - 380 - constants.HUD_MARGIN, 1040 - 300 - constants.HUD_MARGIN)


def first_map(remembered, monitors=BOTH, primary=0) -> tuple[HudPlacement, Outcome]:
    placement = HudPlacement(remembered)
    outcome = placement.handle(Event.LAYOUT_CHANGED, monitors=monitors, primary=primary, size=SIZE)
    return placement, outcome


def test_no_remembered_position_goes_to_the_primary_default_corner() -> None:
    _, outcome = first_map(None)
    assert outcome.move_to == CORNER


def test_the_default_corner_is_on_the_primary_monitor_even_if_listed_second() -> None:
    _, outcome = first_map(None, monitors=(SECOND, PRIMARY), primary=1)
    assert outcome.move_to == CORNER


def test_remembered_position_on_a_secondary_monitor_is_kept() -> None:
    _, outcome = first_map((2000, 100))
    assert outcome.move_to == (2000, 100)


def test_remembered_position_whose_monitor_is_gone_goes_to_the_default_corner() -> None:
    _, outcome = first_map((2000, 100), monitors=(PRIMARY,))
    assert outcome.move_to == CORNER


def test_partly_off_screen_remembered_position_is_clamped() -> None:
    # Centre (3040, 250) lies on the second monitor, but the window overhangs its right edge.
    _, outcome = first_map((2900, -50))
    assert outcome.move_to == (3200 - 380, 0)


def test_a_layout_change_that_still_fits_after_placement_does_not_place_again() -> None:
    placement, _ = first_map(None)
    again = placement.handle(
        Event.LAYOUT_CHANGED, monitors=BOTH, primary=0, size=SIZE, position=CORNER
    )
    assert again == Outcome(None, False)


def test_window_straddling_two_monitors_follows_its_centre() -> None:
    placement, _ = first_map(None)
    # Centre (2010, 650) lies on the second monitor: clamp into its work area.
    outcome = placement.handle(
        Event.LAYOUT_CHANGED, monitors=BOTH, primary=0, size=SIZE, position=(1820, 500)
    )
    assert outcome.move_to == (1920, 500)

    # Centre (1810, 650) lies on the primary monitor: clamp into that one.
    outcome = placement.handle(
        Event.LAYOUT_CHANGED, monitors=BOTH, primary=0, size=SIZE, position=(1620, 500)
    )
    assert outcome.move_to == (1920 - 380, 500)


def test_size_change_near_the_bottom_edge_clamps_up() -> None:
    placement, _ = first_map(None)
    outcome = placement.handle(
        Event.LAYOUT_CHANGED, monitors=BOTH, primary=0, size=(380, 600), position=CORNER
    )
    assert outcome.move_to == (CORNER[0], 1040 - 600)


def test_size_change_that_still_fits_does_not_move() -> None:
    placement, _ = first_map(None)
    outcome = placement.handle(
        Event.LAYOUT_CHANGED, monitors=BOTH, primary=0, size=(96, 34), position=CORNER
    )
    assert outcome == Outcome(None, False)


def test_monitor_removed_after_placement_moves_the_hud_onto_the_primary() -> None:
    placement, _ = first_map((2000, 100))
    outcome = placement.handle(
        Event.LAYOUT_CHANGED, monitors=(PRIMARY,), primary=0, size=SIZE, position=(2000, 100)
    )
    assert outcome.move_to == (1920 - 380, 100)


def test_a_settle_before_first_placement_does_nothing() -> None:
    placement = HudPlacement(None)
    outcome = placement.handle(Event.MOVED, position=(5, 5))
    assert outcome == Outcome(None, False)


def test_unrealised_window_size_does_nothing() -> None:
    placement = HudPlacement(None)
    outcome = placement.handle(Event.LAYOUT_CHANGED, monitors=BOTH, primary=0, size=(1, 1))
    assert outcome == Outcome(None, False)
    # Not placed yet: the next layout change with a real size still places it.
    again = placement.handle(Event.LAYOUT_CHANGED, monitors=BOTH, primary=0, size=SIZE)
    assert again.move_to == CORNER


def test_no_monitors_does_nothing() -> None:
    placement = HudPlacement(None)
    outcome = placement.handle(Event.LAYOUT_CHANGED, monitors=(), primary=0, size=SIZE)
    assert outcome == Outcome(None, False)


def test_moving_to_a_new_position_saves_once() -> None:
    placement, _ = first_map((100, 100))
    moved = placement.handle(Event.MOVED, monitors=BOTH, primary=0, size=SIZE, position=(300, 300))
    assert moved == Outcome(None, True)
    placement.saved((300, 300))
    again = placement.handle(Event.MOVED, monitors=BOTH, primary=0, size=SIZE, position=(300, 300))
    assert again.save is False


def test_a_save_that_was_never_confirmed_is_asked_for_again() -> None:
    placement, _ = first_map((100, 100))
    first = placement.handle(Event.MOVED, position=(300, 300))
    assert first.save is True
    # The caller's save failed, so it never calls saved(): the same position still needs saving.
    retry = placement.handle(Event.MOVED, position=(300, 300))
    assert retry.save is True


def test_moving_back_to_the_last_saved_position_does_not_save() -> None:
    placement, _ = first_map((100, 100))
    placement.handle(Event.MOVED, monitors=BOTH, primary=0, size=SIZE, position=(300, 300))
    placement.saved((300, 300))
    placement.handle(Event.MOVED, monitors=BOTH, primary=0, size=SIZE, position=(100, 100))
    placement.saved((100, 100))
    # (100, 100) was saved last, so returning to it later saves nothing.
    back = placement.handle(Event.MOVED, monitors=BOTH, primary=0, size=SIZE, position=(100, 100))
    assert back.save is False


def test_the_remembered_position_counts_as_saved() -> None:
    placement, _ = first_map((100, 100))
    outcome = placement.handle(
        Event.MOVED, monitors=BOTH, primary=0, size=SIZE, position=(100, 100)
    )
    assert outcome.save is False


def test_a_new_default_corner_is_saved_once_settled() -> None:
    placement, outcome = first_map(None)
    settled = placement.handle(
        Event.MOVED, monitors=BOTH, primary=0, size=SIZE, position=outcome.move_to
    )
    assert settled.save is True
    placement.saved(outcome.move_to)
    assert placement.handle(Event.MOVED, position=outcome.move_to).save is False


def test_a_settled_move_is_reported_even_without_geometry() -> None:
    placement, _ = first_map((100, 100))
    outcome = placement.handle(Event.MOVED, monitors=(), primary=0, size=(0, 0), position=(5, 5))
    assert outcome == Outcome(None, True)
