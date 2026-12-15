import subprocess
import os
from pathlib import Path

# A commit running this test exports GIT_INDEX_FILE; it must not reach the temp repos.
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
HOOK = Path(__file__).resolve().parent.parent / ".githooks" / "check-size"


def _run(repo, files):
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=ENV)
    for name, size in files.items():
        p = repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x" * size)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, env=ENV)
    return subprocess.run([str(HOOK)], cwd=repo, capture_output=True, text=True, env=ENV)


def test_rejects_large_file_with_split_instructions(tmp_path):
    r = _run(tmp_path, {"big.py": 20_004, "ok.py": 20_000})
    assert r.returncode == 1
    assert "big.py (5001 tokens)" in r.stderr and "ok.py" not in r.stderr
    assert "Split each file" in r.stderr


def test_ignores_lockfiles_codegen_and_unstaged(tmp_path):
    r = _run(tmp_path, {"skills-lock.json": 50_000, "x_pb2.py": 50_000, "small.py": 10})
    (tmp_path / "unstaged.py").write_text("x" * 50_000)
    assert r.returncode == 0, r.stderr
    assert subprocess.run([str(HOOK)], cwd=tmp_path, env=ENV).returncode == 0
