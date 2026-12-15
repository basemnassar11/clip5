"""Command-line entry point and the Clip5 command vocabulary.

Parsing is shared by the CLI and by a running instance: the local process
parses once to reject bad input before a display is required, then hands the
same option to ``Gtk.Application`` over the session bus. A second invocation
therefore routes its command to the primary instance and exits.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from enum import StrEnum
from typing import NoReturn

from . import __version__, backend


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
    return parser


def parse_command(argv: Sequence[str] | None = None) -> Command:
    """Return the single command encoded in ``argv``.

    Raises ``CommandLineError`` when the arguments are invalid; ``--help`` and
    ``--version`` raise it with status 0 after printing their output.
    """
    namespace = build_parser().parse_args(argv)
    command = namespace.command
    if not isinstance(command, Command):
        raise CommandLineError(2, "clip5: no command was given\n")
    return command


def main(argv: Sequence[str] | None = None) -> int:
    try:
        command = parse_command(argv)
    except CommandLineError as error:
        return error.status

    try:
        backend.validate_backend()
    except backend.BackendError as exc:
        print(f"clip5: {exc}", file=sys.stderr)
        _log_refusal(exc)
        return 1

    from .app import Clip5Application

    return Clip5Application().run(["clip5", COMMAND_OPTIONS[command]])


def _log_refusal(error: backend.BackendError) -> None:
    from .logging import create_log

    create_log().error("startup-refused", error.reason)


if __name__ == "__main__":
    sys.exit(main())
