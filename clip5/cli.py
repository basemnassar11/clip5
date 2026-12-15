"""Command-line entry point for Clip5."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from . import __version__, backend


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clip5",
        description="A floating clipboard history HUD for Ubuntu GNOME.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"clip5 {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    build_parser().parse_args(argv)

    try:
        backend.validate_backend()
    except backend.BackendError as exc:
        print(f"clip5: {exc}", file=sys.stderr)
        return 1

    from .app import Clip5Application

    return Clip5Application().run([])


if __name__ == "__main__":
    sys.exit(main())
