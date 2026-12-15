"""The Sensitive Filter: marks clipboard text as ineligible for Capture.

This module is deliberately free of GTK imports. Built-in patterns cover the
private-key blocks Clip5 must never send to Recents; user-supplied regular
expressions extend the list. Candidate clipboard text is never included in a
warning, an exception message, or a log line.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

# Armored private-key headers from OpenSSL, OpenSSH, and GnuPG. Matching the
# header alone also rejects a partially copied block, which is the safer
# failure mode for a heuristic filter.
_BUILTIN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----", re.IGNORECASE),
    re.compile(r"-----BEGIN OPENSSH PRIVATE KEY-----", re.IGNORECASE),
    re.compile(r"-----BEGIN PGP PRIVATE KEY BLOCK-----", re.IGNORECASE),
)


class SensitiveFilter:
    """Decides whether clipboard text must be skipped without being stored.

    ``patterns`` are user-supplied regular expressions. A pattern that does not
    compile is skipped and reported through ``invalid_patterns`` so the app can
    warn without ever handling the candidate text.
    """

    def __init__(
        self,
        *,
        enabled: bool = True,
        patterns: Iterable[str] = (),
    ) -> None:
        self._enabled = bool(enabled)
        compiled: list[re.Pattern[str]] = []
        invalid: list[str] = []
        for pattern in patterns:
            if not isinstance(pattern, str):
                continue
            try:
                compiled.append(re.compile(pattern))
            except re.error:
                invalid.append(pattern)
        self._patterns = _BUILTIN_PATTERNS + tuple(compiled)
        self._invalid_patterns = tuple(invalid)

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def invalid_patterns(self) -> tuple[str, ...]:
        """The user patterns that failed to compile, without candidate text."""
        return self._invalid_patterns

    @property
    def invalid_pattern_count(self) -> int:
        return len(self._invalid_patterns)

    def is_sensitive(self, text: object) -> bool:
        if not self._enabled or not isinstance(text, str) or not text:
            return False
        return any(pattern.search(text) for pattern in self._patterns)
