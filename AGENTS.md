# Agent rules

- **Bump the version on every change**: increment `__version__` in `clip5/__init__.py` (patch for fixes, minor for features) in the same commit.
- **5,000-token file limit**: the pre-commit hook (`.githooks/pre-commit`, enabled by `make hooks`) rejects staged files over 5,000 tokens (bytes/4, ~20 KB). Lockfiles, generated code and vendored skills are exempt. When it fires, split the file by responsibility as its message describes; keep new files under the limit as you write them.
