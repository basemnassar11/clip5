"""Command-line entry point and the Clip5 command vocabulary.

Parsing is shared by the CLI and by a running instance: the local process
parses once to reject bad input before a display is required, then hands the
same option to ``Gtk.Application`` over the session bus. A second invocation
therefore routes its command to the primary instance and exits.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Sequence
from enum import StrEnum
from typing import TYPE_CHECKING, NoReturn

from . import __version__, backend

if TYPE_CHECKING:
    from .controller import ClipController


class Command(StrEnum):
    """A command that a running Clip5 instance performs."""

    SHOW = "show"
    HIDE = "hide"
    TOGGLE = "toggle"
    PAUSE = "pause"
    RESUME = "resume"
    CLEAR = "clear"
    QUIT = "quit"


COMMAND_OPTIONS: dict[Command, str] = {
    command: f"--{command.value}" for command in Command
}

COMMAND_HELP: dict[Command, str] = {
    Command.SHOW: "show the HUD (the default)",
    Command.HIDE: "hide the HUD and keep recording",
    Command.TOGGLE: "show a hidden HUD or hide a visible one",
    Command.PAUSE: "stop capturing clipboard text for this session",
    Command.RESUME: "start capturing clipboard text again",
    Command.CLEAR: "remove every Entry from Pins and Recents",
    Command.QUIT: "flush history, release the HUD, and exit",
}


def apply_command(controller: ClipController, command: Command) -> None:
    """Perform ``command`` on the controller. Quit is the application's, not the controller's."""
    {
        Command.SHOW: controller.show,
        Command.HIDE: controller.hide,
        Command.TOGGLE: controller.toggle_visible,
        Command.PAUSE: controller.pause,
        Command.RESUME: controller.resume,
        Command.CLEAR: controller.clear_all,
    }[command]()


class CommandLineError(Exception):
    """The command line was rejected before any command was dispatched."""

    def __init__(self, status: int, message: str = "") -> None:
        super().__init__(message)
        self.status = status


class CommandLineParser(argparse.ArgumentParser):
    """An ``ArgumentParser`` that reports instead of exiting the process."""

    def exit(self, status: int = 0, message: str | None = None) -> NoReturn:
        if message:
            self._print_message(message, sys.stderr)
        raise CommandLineError(status)


def build_parser() -> CommandLineParser:
    parser = CommandLineParser(
        prog="clip5",
        description="A floating clipboard history HUD for Ubuntu GNOME.",
        epilog="A second clip5 invocation routes its command to the running instance.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"clip5 {__version__}",
    )
    commands = parser.add_mutually_exclusive_group()
    for command in Command:
        commands.add_argument(
            COMMAND_OPTIONS[command],
            dest="command",
            action="store_const",
            const=command,
            help=COMMAND_HELP[command],
        )
    parser.set_defaults(command=Command.SHOW)

    archive = parser.add_argument_group(
        "archive", "the opt-in Archive of past Captures (see archive_enabled in config.json)"
    ).add_mutually_exclusive_group()
    archive.add_argument(
        "--archive-search",
        metavar="QUERY",
        help="list archived text containing QUERY, ignoring case, newest first ('' lists all)",
    )
    archive.add_argument(
        "--archive-copy",
        metavar="ID",
        type=int,
        help="copy the archived record ID (from --archive-search) to the clipboard",
    )
    archive.add_argument(
        "--archive-clear", action="store_true", help="delete every archived record"
    )

    integrations = parser.add_argument_group("desktop integration")
    integrations.add_argument(
        "--install-shortcut",
        action="store_true",
        help="install the opt-in Super+Shift+V GNOME keybinding",
    )
    integrations.add_argument(
        "--uninstall-shortcut",
        action="store_true",
        help="remove the Clip5 Super+Shift+V keybinding",
    )
    integrations.add_argument(
        "--install-autostart",
        action="store_true",
        help="start Clip5 at GNOME login",
    )
    integrations.add_argument(
        "--uninstall-autostart",
        action="store_true",
        help="stop starting Clip5 at GNOME login",
    )
    return parser


def parse_arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse ``argv``; raise ``CommandLineError`` when invalid, or with status 0
    after ``--help`` and ``--version`` print their output."""
    return build_parser().parse_args(argv)


def parse_command(argv: Sequence[str] | None = None) -> Command:
    """Return the single command encoded in ``argv``."""
    return command_of(parse_arguments(argv))


def command_of(namespace: argparse.Namespace) -> Command:
    command = namespace.command
    if not isinstance(command, Command):
        raise CommandLineError(2, "clip5: no command was given\n")
    return command


def main(argv: Sequence[str] | None = None) -> int:
    raw_arguments = list(argv) if argv is not None else sys.argv[1:]
    installer_action = _installer_action(raw_arguments)
    if installer_action is not None:
        return _run_installer(installer_action)

    try:
        namespace = parse_arguments(raw_arguments)
        command = command_of(namespace)
    except CommandLineError as error:
        return error.status
    if namespace.archive_search is not None or namespace.archive_clear:
        return _run_archive(namespace.archive_search)

    try:
        backend.validate_backend()
    except backend.BackendError as exc:
        print(f"clip5: {exc}", file=sys.stderr)
        _log_refusal(exc)
        return 1

    from .app import Clip5Application

    if namespace.archive_copy is not None:
        return Clip5Application().run(["clip5", "--archive-copy", str(namespace.archive_copy)])
    return Clip5Application().run(["clip5", COMMAND_OPTIONS[command]])


_INSTALLER_FLAGS = {
    "--install-shortcut": "install-shortcut",
    "--uninstall-shortcut": "uninstall-shortcut",
    "--install-autostart": "install-autostart",
    "--uninstall-autostart": "uninstall-autostart",
}


def _installer_action(arguments: Sequence[str]) -> str | None:
    for flag, action in _INSTALLER_FLAGS.items():
        if flag in arguments:
            return action
    return None


def _run_installer(action: str) -> int:
    from . import integrations

    try:
        desktop = integrations.for_system()
        if action == "install-shortcut":
            desktop.install_shortcut()
            print(
                f"clip5: installed {desktop.shortcut_binding} -> "
                f"{desktop.shortcut_command}"
            )
        elif action == "uninstall-shortcut":
            desktop.uninstall_shortcut()
            print(f"clip5: removed the {desktop.shortcut_binding} keybinding")
        elif action == "install-autostart":
            print(f"clip5: installed autostart entry {desktop.install_autostart()}")
        elif action == "uninstall-autostart":
            desktop.uninstall_autostart()
            print("clip5: removed the autostart entry")
    except (integrations.ShortcutError, OSError) as error:
        print(f"clip5: {error}", file=sys.stderr)
        return 1
    return 0


PREVIEW_CHARS = 80


def _run_archive(query: str | None) -> int:
    """Search (``query``) or clear the Archive in this process: no display, no app."""
    import sqlite3

    from .archive import Archive, default_archive_path

    archive = Archive(default_archive_path())
    try:
        if query is None:
            archive.clear()
            return 0
        for record in archive.search(query):
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(record.last_seen))
            print(f"{record.id:>5}  {when}  ×{record.count:<3}  {_preview(record.text)}")
    except sqlite3.Error as error:
        print(f"clip5: could not read the Archive: {error}", file=sys.stderr)
        return 1
    finally:
        archive.close()
    return 0


def _preview(text: str) -> str:
    line = " ".join(text.strip().replace("\r\n", "\n").replace("\n", "↵").split())
    return line if len(line) <= PREVIEW_CHARS else line[: PREVIEW_CHARS - 1] + "…"


def _log_refusal(error: backend.BackendError) -> None:
    from .logging import create_log

    create_log().error("startup-refused", error.reason)


if __name__ == "__main__":
    sys.exit(main())
