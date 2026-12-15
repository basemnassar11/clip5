import subprocess
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / ".githooks" / "pre-commit"


def _run(repo, files):
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for name, size in files.items():
        p = repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x" * size)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    return subprocess.run([str(HOOK)], cwd=repo, capture_output=True, text=True)


def test_rejects_large_file_with_split_instructions(tmp_path):
    r = _run(tmp_path, {"big.py": 20_004, "ok.py": 20_000})
    assert r.returncode == 1
    assert "big.py (5001 tokens)" in r.stderr and "ok.py" not in r.stderr
    assert "Split each file" in r.stderr


def test_ignores_lockfiles_codegen_and_unstaged(tmp_path):
    r = _run(tmp_path, {"skills-lock.json": 50_000, "x_pb2.py": 50_000, "small.py": 10})
    (tmp_path / "unstaged.py").write_text("x" * 50_000)
    assert r.returncode == 0, r.stderr
    assert subprocess.run([str(HOOK)], cwd=tmp_path).returncode == 0
