# Coding standards

Read during review. Each rule is a judgement call; tooling (ruff, the size limit, pytest) covers the mechanical ones.

- **Replace, don't layer tests.** When a module is deepened, tests at its new interface replace the older tests that reached past it. Flag old tests left beside new ones that cover the same behaviour.
- **Real seams only.** A new seam needs two adapters (a test-only in-memory adapter counts as one beside the real one). Flag a port, parameter or hook nothing varies across.
- **Glossary vocabulary.** Domain names (Entry, Pin, Recents, Capture, HUD, Sensitive Filter, ...) follow `GLOSSARY.md`. Flag synonyms and terms the glossary lists to avoid.
- **GTK stays in adapters.** Policy lives in GTK-free modules testable with plain values (see `docs/adr/0001-gtk3-xwayland.md`); GTK code only translates events and applies results.
- **One source per default.** A default value (a limit, a size, a timeout) is defined once and referenced everywhere else. Flag the same literal standing in for one setting in several modules.
- **Writes report their outcome.** A method that writes (clipboard, file, database) returns or raises so its caller can tell success from failure. Flag a write whose failure only shows up as UI state.
- **Name the action, not the flag.** Each function does one thing its name says. Flag a parameter whose `None` or boolean value switches the function to a different action; split it into two functions.
