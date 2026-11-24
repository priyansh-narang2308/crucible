"""run_phase_f.upstream_hits: a feature present on the upstream ref is found; absent is empty."""
import importlib.util
import subprocess
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "run_phase_f", Path(__file__).resolve().parents[2] / "scripts/run_phase_f.py")
F = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(F)


def _git(repo, *a):
    subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)


def test_upstream_hits(tmp_path):
    r = tmp_path / "r"
    (r / "src").mkdir(parents=True)
    (r / "src/m.py").write_text("x = 1\n")
    _git(r, "init", "-q")
    _git(r, "-c", "user.email=t@t", "-c", "user.name=t", "add", ".")
    _git(r, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
    _git(r, "tag", "base")
    (r / "src/m.py").write_text("def parse(conflicts_with=None):\n    pass\n")
    _git(r, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qam", "later")
    assert F.upstream_hits(r, "base", ["conflicts_with"]) == {}
    hits = F.upstream_hits(r, "HEAD", ["conflicts_with", "response_file"])
    assert list(hits) == ["conflicts_with"] and "src/m.py:1" in hits["conflicts_with"][0]
