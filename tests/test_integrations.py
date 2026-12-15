"""Integrations object: shortcut and autostart, against an in-memory gsettings."""

from __future__ import annotations

from pathlib import Path

import pytest

from clip5.integrations import Integrations
from clip5.shortcuts import (
    BINDING,
    CUSTOM_PATH,
    CUSTOM_SCHEMA,
    CUSTOM_SCHEMA_PREFIX,
    MEDIA_SCHEMA,
    ShortcutError,
)

OTHER_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom0/"
OTHER_SCHEMA = CUSTOM_SCHEMA_PREFIX + OTHER_PATH
WM_SCHEMA = "org.gnome.desktop.wm.keybindings"
LAUNCHER = "/opt/my apps/clip5"


class InMemoryGSettings:
    """Mirrors get/set/reset/list-recursively on GVariant text, as gsettings prints it."""

    def __init__(self) -> None:
        self.values: dict[tuple[str, str], str] = {}
        self.unavailable = False
        self.fail_writes = False

    def get(self, schema: str, key: str) -> str:
        if self.unavailable:
            raise ShortcutError(f"could not read {schema} {key}")
        default = "@as []" if key == "custom-keybindings" else "''"
        return self.values.get((schema, key), default)

    def set(self, schema: str, key: str, value: str) -> None:
        if self.fail_writes:
            raise ShortcutError(f"could not write {schema} {key}")
        self.values[(schema, key)] = value

    def reset(self, schema: str, key: str) -> None:
        self.values.pop((schema, key), None)

    def list_recursively(self, schema: str) -> str:
        return "".join(
            f"{s} {k} {v}\n" for (s, k), v in self.values.items() if s == schema
        )


class RecordingLog:
    def __init__(self) -> None:
        self.warnings: list[tuple[str, str | None]] = []

    def warning(self, event: str, detail: str | None = None) -> None:
        self.warnings.append((event, detail))


@pytest.fixture
def gsettings() -> InMemoryGSettings:
    return InMemoryGSettings()


@pytest.fixture
def autostart_path(tmp_path: Path) -> Path:
    return tmp_path / "autostart" / "clip5.desktop"


@pytest.fixture
def integrations(gsettings: InMemoryGSettings, autostart_path: Path) -> Integrations:
    return Integrations(gsettings, autostart_path, LAUNCHER)


def test_shortcut_install_status_and_uninstall(
    integrations: Integrations, gsettings: InMemoryGSettings
) -> None:
    assert integrations.shortcut_installed() is False

    integrations.install_shortcut()

    assert integrations.shortcut_installed() is True
    assert gsettings.get(CUSTOM_SCHEMA, "command") == "'\\'/opt/my apps/clip5\\' --toggle'"
    assert gsettings.get(CUSTOM_SCHEMA, "binding") == f"'{BINDING}'"

    assert integrations.uninstall_shortcut() is True
    assert integrations.shortcut_installed() is False
    assert integrations.uninstall_shortcut() is False


def test_autostart_install_status_and_uninstall(
    integrations: Integrations, autostart_path: Path
) -> None:
    assert integrations.autostart_installed() is False

    assert integrations.install_autostart() == autostart_path

    assert integrations.autostart_installed() is True
    assert f'Exec="{LAUNCHER}"\n' in autostart_path.read_text()
    assert integrations.uninstall_autostart() is True
    assert integrations.autostart_installed() is False
    assert integrations.uninstall_autostart() is False


def test_install_is_refused_when_another_custom_keybinding_uses_the_binding(
    integrations: Integrations, gsettings: InMemoryGSettings
) -> None:
    gsettings.set(MEDIA_SCHEMA, "custom-keybindings", f"['{OTHER_PATH}']")
    gsettings.set(OTHER_SCHEMA, "binding", "'<Shift><Super>V'")

    with pytest.raises(ShortcutError, match="another custom keybinding"):
        integrations.install_shortcut()

    assert integrations.shortcut_installed() is False
    assert (CUSTOM_SCHEMA, "command") not in gsettings.values


def test_install_is_refused_when_a_gnome_shortcut_uses_the_binding(
    integrations: Integrations, gsettings: InMemoryGSettings
) -> None:
    gsettings.set(WM_SCHEMA, "switch-input-source", f"['{BINDING}', 'XF86Keyboard']")

    with pytest.raises(ShortcutError, match="switch-input-source"):
        integrations.install_shortcut()

    assert integrations.shortcut_installed() is False


def test_install_is_refused_when_keybinding_settings_are_unavailable(
    integrations: Integrations, gsettings: InMemoryGSettings
) -> None:
    gsettings.unavailable = True

    with pytest.raises(ShortcutError, match="unavailable"):
        integrations.install_shortcut()


def test_unparsable_values_do_not_crash_conflict_detection(
    integrations: Integrations, gsettings: InMemoryGSettings
) -> None:
    gsettings.set(MEDIA_SCHEMA, "custom-keybindings", f"garbage, ['{OTHER_PATH}'")
    integrations.install_shortcut()
    assert integrations.shortcut_installed() is True

    gsettings.set(WM_SCHEMA, "close", "{not a list")
    integrations.install_shortcut()  # still not a conflict


def test_unparsable_other_binding_that_spells_the_target_is_a_conflict(
    integrations: Integrations, gsettings: InMemoryGSettings
) -> None:
    gsettings.set(MEDIA_SCHEMA, "custom-keybindings", f"['{OTHER_PATH}']")
    gsettings.set(OTHER_SCHEMA, "binding", BINDING)  # no quotes: not valid GVariant text

    with pytest.raises(ShortcutError, match="another custom keybinding"):
        integrations.install_shortcut()


def test_uninstall_leaves_other_custom_keybindings_untouched(
    integrations: Integrations, gsettings: InMemoryGSettings
) -> None:
    gsettings.set(MEDIA_SCHEMA, "custom-keybindings", f"['{OTHER_PATH}']")
    gsettings.set(OTHER_SCHEMA, "binding", "'<Super>x'")
    integrations.install_shortcut()

    integrations.uninstall_shortcut()

    assert gsettings.get(MEDIA_SCHEMA, "custom-keybindings") == f"['{OTHER_PATH}']"
    assert gsettings.get(OTHER_SCHEMA, "binding") == "'<Super>x'"
    assert CUSTOM_PATH not in gsettings.get(MEDIA_SCHEMA, "custom-keybindings")


def test_toggles_flip_state_and_report_it(integrations: Integrations) -> None:
    assert integrations.toggle_shortcut() is True
    assert integrations.shortcut_installed() is True
    assert integrations.toggle_shortcut() is False
    assert integrations.toggle_autostart() is True
    assert integrations.autostart_installed() is True
    assert integrations.toggle_autostart() is False


def test_failed_shortcut_toggle_reports_real_state_and_logs_without_content(
    gsettings: InMemoryGSettings, autostart_path: Path
) -> None:
    gsettings.fail_writes = True
    log = RecordingLog()
    integrations = Integrations(gsettings, autostart_path, LAUNCHER, log)  # type: ignore[arg-type]

    assert integrations.toggle_shortcut() is False

    assert log.warnings == [("shortcut-toggle-failed", "ShortcutError")]


def test_failed_autostart_toggle_reports_real_state_and_logs_without_content(
    gsettings: InMemoryGSettings, tmp_path: Path
) -> None:
    (tmp_path / "blocker").write_text("not a directory")
    log = RecordingLog()
    integrations = Integrations(
        gsettings, tmp_path / "blocker" / "x.desktop", LAUNCHER, log  # type: ignore[arg-type]
    )

    assert integrations.toggle_autostart() is False

    assert [event for event, _ in log.warnings] == ["autostart-toggle-failed"]
    assert "x.desktop" not in str(log.warnings)
