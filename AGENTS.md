# Agent rules

- **Bump the version once per merge to main that changes `clip5/`**: raise `__version__` in `clip5/__init__.py` above main's (minor if the merge adds any feature, else patch). Docs, scripts and CI changes need no bump. Parallel ticket branches leave it alone; whoever merges to main bumps it. `scripts/check-version.sh` checks it in CI.
- **5,000-token file limit**: the pre-commit hook (`.githooks/pre-commit`, enabled by `make hooks`) rejects staged files over 5,000 tokens (bytes/4, ~20 KB), then runs `ruff check` and `pytest`. Lockfiles, generated code and vendored skills are exempt from the size limit. When it fires, split the file by responsibility as its message describes; keep new files under the limit as you write them.
- **See the HUD without a desktop**: `scripts/render_hud.py --help` renders its states offscreen to PNG, with stress Entries, Large Text, widget sizes and Tab order.
- **Drive the real app without touching your data**: `scripts/smoke.sh` runs a CLI command against a throwaway instance and prints the exit code, the clipboard, a HUD screenshot and the log. Typecheck with `make typecheck`.
- **Re-record the README demo**: `scripts/record_demo.py` drives the real app on a throwaway instance and writes `docs/demo.gif` plus a LinkedIn MP4; its header lists the recording gotchas.
