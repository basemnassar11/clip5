"""Pause and Sensitive Filter behavior through the ClipController seam."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from clip5.config import Config
from clip5.storage import HistoryStore
from conftest import ControllerHarness

PEM_PRIVATE_KEY = (
    "-----BEGIN RSA PRIVATE KEY-----\n"
    "MIIEowIBAAKCAQEA0examplekeymaterial\n"
    "-----END RSA PRIVATE KEY-----"
)
OPENSSH_PRIVATE_KEY = (
    "-----BEGIN OPENSSH PRIVATE KEY-----\n"
    "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAAB\n"
    "-----END OPENSSH PRIVATE KEY-----"
)
PGP_PRIVATE_KEY = (
    "-----BEGIN PGP PRIVATE KEY BLOCK-----\n\n"
    "lQOYBGexamplekeymaterial\n"
    "-----END PGP PRIVATE KEY BLOCK-----"
)
ENCRYPTED_PEM_PRIVATE_KEY = (
    "-----BEGIN ENCRYPTED PRIVATE KEY-----\n"
    "MIIFHDBOBgkqhkiG9w0BBQ0wQTApBgkqhkiG9w0BBQwwHAQIexample\n"
    "-----END ENCRYPTED PRIVATE KEY-----"
)

PRIVATE_KEY_BLOCKS = pytest.mark.parametrize(
    "block",
    [
        PEM_PRIVATE_KEY,
        OPENSSH_PRIVATE_KEY,
        PGP_PRIVATE_KEY,
        ENCRYPTED_PEM_PRIVATE_KEY,
        f"# deploy key\n{PEM_PRIVATE_KEY}\n",
    ],
    ids=["pem", "openssh", "pgp", "encrypted-pem", "embedded"],
)


def recents_text(harness: ControllerHarness) -> list[str]:
    return [entry.text for entry in harness.controller.snapshot().recents]


def test_a_new_controller_starts_unpaused(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()

    assert harness.controller.snapshot().paused is False


def test_pause_stops_new_captures_and_keeps_existing_entries(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("already captured")
    harness.states.clear()

    harness.controller.pause()
    harness.monitor.emit("copied while paused")

    state = harness.controller.snapshot()
    assert state.paused is True
    assert [entry.text for entry in state.recents] == ["already captured"]
    assert harness.states == [state]


def test_pausing_twice_does_not_notify_again(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.controller.pause()
    harness.states.clear()

    harness.controller.pause()

    assert harness.states == []


def test_an_in_flight_clipboard_callback_is_ignored_when_paused(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    in_flight_callback = harness.monitor.listener
    assert in_flight_callback is not None
    harness.controller.pause()
    harness.states.clear()

    in_flight_callback("requested before the pause")

    assert harness.controller.snapshot().recents == ()
    assert harness.states == []


def test_resume_captures_only_the_next_clipboard_change(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("before pause")
    harness.controller.pause()
    harness.monitor.emit("during pause")
    harness.states.clear()

    harness.controller.resume()

    assert recents_text(harness) == ["before pause"]
    assert harness.states == [harness.controller.snapshot()]

    harness.monitor.emit("after resume")

    assert recents_text(harness) == ["after resume", "before pause"]


def test_toggle_pause_alternates_and_notifies_subscribers(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.states.clear()

    harness.controller.toggle_pause()
    harness.monitor.emit("ignored")
    harness.controller.toggle_pause()
    harness.monitor.emit("captured")

    assert [state.paused for state in harness.states] == [True, False, False]
    assert recents_text(harness) == ["captured"]


def test_copy_back_still_works_while_paused(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller()
    harness.monitor.emit("available")
    harness.controller.pause()
    harness.states.clear()

    harness.controller.copy_back("available")

    assert harness.clipboard.writes == ["available"]
    assert harness.controller.snapshot().copied_text == "available"
    assert harness.states[-1].copied_text == "available"


def test_pause_is_not_persisted_across_restart(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    first = make_controller()
    first.monitor.emit("saved entry")
    first.controller.pause()
    first.controller.stop()

    restarted = make_controller(history_store=HistoryStore(history_path))

    state = restarted.controller.snapshot()
    assert state.paused is False
    assert [entry.text for entry in state.recents] == ["saved entry"]


@PRIVATE_KEY_BLOCKS
def test_private_key_blocks_are_skipped_silently_by_default(
    make_controller: Callable[..., ControllerHarness],
    block: str,
) -> None:
    harness = make_controller()

    harness.monitor.emit(block)

    assert harness.controller.snapshot().recents == ()
    assert harness.states == []


def test_public_key_and_certificate_blocks_are_still_captured(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    public_pgp = (
        "-----BEGIN PGP PUBLIC KEY BLOCK-----\n\n"
        "mQENBGexamplepublickey\n"
        "-----END PGP PUBLIC KEY BLOCK-----"
    )
    certificate = "-----BEGIN CERTIFICATE-----\nMIIBexamplecertificate\n-----END CERTIFICATE-----"
    harness = make_controller()

    harness.monitor.emit(public_pgp)
    harness.monitor.emit(certificate)

    assert recents_text(harness) == [certificate, public_pgp]


def test_user_regex_extends_the_filter(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller(config=Config(filter_patterns=(r"api[_-]?key\s*=\s*\S+",)))

    harness.monitor.emit("api_key = abc123")
    harness.monitor.emit("ordinary note")

    assert recents_text(harness) == ["ordinary note"]
    assert harness.states[-1].recents[0].text == "ordinary note"


def test_invalid_user_regex_is_skipped_while_valid_patterns_still_apply(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller(
        config=Config(filter_patterns=("(unclosed", r"token=\w+")),
    )

    assert harness.filter.invalid_patterns == ("(unclosed",)
    assert harness.filter.invalid_pattern_count == 1

    harness.monitor.emit("token=abc")
    harness.monitor.emit("normal text")

    assert recents_text(harness) == ["normal text"]


def test_disabled_filter_captures_private_key_blocks(
    make_controller: Callable[..., ControllerHarness],
) -> None:
    harness = make_controller(config=Config(sensitive_filter_enabled=False))

    harness.monitor.emit(PEM_PRIVATE_KEY)

    assert recents_text(harness) == [PEM_PRIVATE_KEY]


def test_filtered_content_never_reaches_the_snapshot_or_history(
    make_controller: Callable[..., ControllerHarness],
    history_path: Path,
) -> None:
    harness = make_controller()

    harness.monitor.emit(PEM_PRIVATE_KEY)
    harness.monitor.emit("visible entry")
    harness.controller.stop()

    state = harness.controller.snapshot()
    assert [entry.text for entry in state.recents] == ["visible entry"]

    raw = history_path.read_text(encoding="utf-8")
    assert "PRIVATE KEY" not in raw
    assert "MIIEow" not in raw
    document = json.loads(raw)
    assert [item["text"] for item in document["recents"]] == ["visible entry"]
