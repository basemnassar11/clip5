"""Ayatana AppIndicator tray integration for Clip5."""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gtk

try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AppIndicator
except (ImportError, ValueError):  # pragma: no cover - host dependency
    AppIndicator = None

from . import constants
from .logging import ApplicationLog
from .models import HUDState

TRAY_ICON = "edit-copy-symbolic"


def _tray_icon_name() -> str:
    theme = Gtk.IconTheme.get_default()
    if theme is not None and theme.has_icon(constants.APP_ID):
        return constants.APP_ID
    return TRAY_ICON


class Clip5Tray:
    """A small tray menu whose state is a projection of the controller."""

    def __init__(
        self,
        *,
        on_show: Callable[[], None],
        on_hide: Callable[[], None],
        on_pause: Callable[[], None],
        on_resume: Callable[[], None],
        on_clear: Callable[[], None],
        on_quit: Callable[[], None],
        on_toggle_shortcut: Callable[[], bool] | None = None,
        on_toggle_autostart: Callable[[], bool] | None = None,
        log: ApplicationLog,
    ) -> None:
        self._on_show = on_show
        self._on_hide = on_hide
        self._on_pause = on_pause
        self._on_resume = on_resume
        self._on_clear = on_clear
        self._on_quit = on_quit
        self._on_toggle_shortcut = on_toggle_shortcut
        self._on_toggle_autostart = on_toggle_autostart
        self._log = log
        self._indicator = None
        self._menu: Gtk.Menu | None = None
        self._show_item: Gtk.CheckMenuItem | None = None
        self._pause_item: Gtk.CheckMenuItem | None = None
        self._clear_item: Gtk.MenuItem | None = None
        self._shortcut_item: Gtk.CheckMenuItem | None = None
        self._autostart_item: Gtk.CheckMenuItem | None = None
        self._syncing = False

        if AppIndicator is None:
            self._log.warning("tray-unavailable", "typelib")
            return

        try:
            icon_name = _tray_icon_name()
            indicator = AppIndicator.Indicator.new(
                "io.github.basemnassar11.Clip5",
                icon_name,
                AppIndicator.IndicatorCategory.APPLICATION_STATUS,
            )
            indicator.set_title("Clip5")
            indicator.set_status(AppIndicator.IndicatorStatus.ACTIVE)
            indicator.set_icon_full(icon_name, "Clip5")
            self._build_menu()
            if self._menu is not None:
                indicator.set_menu(self._menu)
            self._indicator = indicator
        except Exception as error:  # noqa: BLE001 - tray support is optional
            self._log.warning("tray-unavailable", type(error).__name__)
            self._indicator = None

    def _build_menu(self) -> None:
        menu = Gtk.Menu()
        self._menu = menu

        self._show_item = Gtk.CheckMenuItem(label="Show HUD")
        self._show_item.connect("toggled", self._on_show_toggled)
        menu.append(self._show_item)

        self._pause_item = Gtk.CheckMenuItem(label="Pause recording")
        self._pause_item.connect("toggled", self._on_pause_toggled)
        menu.append(self._pause_item)

        self._clear_item = Gtk.MenuItem(label="Clear All")
        self._clear_item.connect("activate", self._on_clear_activated)
        menu.append(self._clear_item)

        self._shortcut_item = Gtk.CheckMenuItem(label="Global shortcut")
        self._shortcut_item.set_sensitive(self._on_toggle_shortcut is not None)
        self._shortcut_item.connect("toggled", self._on_shortcut_toggled)
        menu.append(self._shortcut_item)

        self._autostart_item = Gtk.CheckMenuItem(label="Start at login")
        self._autostart_item.set_sensitive(self._on_toggle_autostart is not None)
        self._autostart_item.connect("toggled", self._on_autostart_toggled)
        menu.append(self._autostart_item)

        menu.append(Gtk.SeparatorMenuItem())

        quit_item = Gtk.MenuItem(label="Quit Clip5")
        quit_item.connect("activate", self._on_quit_activated)
        menu.append(quit_item)

        menu.show_all()

    def render(self, state: HUDState) -> None:
        """Bring the menu labels and checks in line with the controller."""
        if self._indicator is None:
            return
        if (
            self._show_item is None
            or self._pause_item is None
            or self._clear_item is None
        ):
            return

        self._syncing = True
        try:
            self._show_item.set_active(state.visible)
            self._show_item.set_label("Hide HUD" if state.visible else "Show HUD")
            self._pause_item.set_active(state.paused)
            self._pause_item.set_label(
                "Resume recording" if state.paused else "Pause recording"
            )
            self._clear_item.set_sensitive(state.count > 0)
        finally:
            self._syncing = False

    def stop(self) -> None:
        """Remove the indicator and release its menu."""
        if self._indicator is not None:
            try:
                self._indicator.set_status(AppIndicator.IndicatorStatus.PASSIVE)
            except Exception:  # noqa: BLE001 - shutdown must not fail
                pass
            self._indicator = None
        if self._menu is not None:
            self._menu.destroy()
            self._menu = None
        self._show_item = None
        self._pause_item = None
        self._clear_item = None
        self._shortcut_item = None
        self._autostart_item = None

    def set_shortcut_installed(self, installed: bool) -> None:
        if self._shortcut_item is None:
            return
        self._syncing = True
        try:
            self._shortcut_item.set_active(installed)
        finally:
            self._syncing = False

    def set_autostart_installed(self, installed: bool) -> None:
        if self._autostart_item is None:
            return
        self._syncing = True
        try:
            self._autostart_item.set_active(installed)
        finally:
            self._syncing = False

    def _on_shortcut_toggled(self, _item: Gtk.CheckMenuItem) -> None:
        if self._syncing or self._on_toggle_shortcut is None:
            return
        installed = self._on_toggle_shortcut()
        self.set_shortcut_installed(installed)

    def _on_autostart_toggled(self, _item: Gtk.CheckMenuItem) -> None:
        if self._syncing or self._on_toggle_autostart is None:
            return
        installed = self._on_toggle_autostart()
        self.set_autostart_installed(installed)

    def _on_show_toggled(self, item: Gtk.CheckMenuItem) -> None:
        if self._syncing:
            return
        if item.get_active():
            self._on_show()
        else:
            self._on_hide()

    def _on_pause_toggled(self, item: Gtk.CheckMenuItem) -> None:
        if self._syncing:
            return
        if item.get_active():
            self._on_pause()
        else:
            self._on_resume()

    def _on_clear_activated(self, _item: Gtk.MenuItem) -> None:
        if not self._syncing:
            self._on_clear()

    def _on_quit_activated(self, _item: Gtk.MenuItem) -> None:
        if not self._syncing:
            self._on_quit()
