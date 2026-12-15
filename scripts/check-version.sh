#!/usr/bin/env bash
# Fail unless clip5.__version__ on HEAD is greater than on BASE (default: origin/main).
# Changes outside clip5/ (docs, scripts, CI) need no bump.
# Usage: scripts/check-version.sh [base-ref]
set -euo pipefail
base="${1:-origin/main}"
read_version() { git show "$1:clip5/__init__.py" | sed -n 's/^__version__ = "\(.*\)"$/\1/p'; }
if git diff --quiet "$base"...HEAD -- clip5/; then
  echo "no clip5/ changes since $base: no bump needed"; exit 0
fi
old=$(read_version "$base")
new=$(read_version HEAD)
disk=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' clip5/__init__.py)
if [ "$disk" != "$new" ]; then
  echo "clip5/__init__.py has an uncommitted bump to $disk: commit it, this check reads HEAD ($new)" >&2
  exit 1
fi
python3 - "$old" "$new" <<'PY'
import sys
old, new = sys.argv[1:]
parse = lambda v: tuple(int(p) for p in v.split("."))
if parse(new) <= parse(old):
    sys.exit(f"version {new} must be greater than {old} on the base branch: "
             "bump clip5/__init__.py (minor if any feature, else patch)")
print(f"version {old} -> {new}")
PY
