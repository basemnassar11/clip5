"""Import every GTK-facing module so broken wiring fails in `make test`."""

import importlib

import pytest

pytest.importorskip("gi")


@pytest.mark.parametrize(
    "module",
    ["clip5.app", "clip5.window", "clip5.tray", "clip5.hud", "clip5.hud_card", "clip5.hud_pill"],
)
def test_gtk_module_imports(module):
    importlib.import_module(module)
