#!/usr/bin/env bash
# Fail unless clip5.__version__ on HEAD is greater than on BASE (default: origin/main).
# Usage: scripts/check-version.sh [base-ref]
set -euo pipefail
base="${1:-origin/main}"
read_version() { git show "$1:clip5/__init__.py" | sed -n 's/^__version__ = "\(.*\)"$/\1/p'; }
old=$(read_version "$base")
new=$(read_version HEAD)
python3 - "$old" "$new" <<'PY'
import sys
old, new = sys.argv[1:]
parse = lambda v: tuple(int(p) for p in v.split("."))
if parse(new) <= parse(old):
    sys.exit(f"version {new} must be greater than {old} on the base branch: "
             "bump clip5/__init__.py (minor if any feature, else patch)")
print(f"version {old} -> {new}")
PY
