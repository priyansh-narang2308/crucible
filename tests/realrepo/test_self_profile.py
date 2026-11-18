"""REAL REPO (self): profile, dependency resolution and a 3x Docker test baseline on the
crucible repository itself. It is a genuine Git repo (src layout, uv.lock), but it is NOT the
organiser-supplied repository; P3 remains blocked until that repo is available."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from crucible import repo as R
from crucible.package import PY_IMAGE
from crucible.profile import profile_static, resolve_requirements, run_baseline

ROOT = Path(__file__).resolve().parents[2]
pytestmark = [pytest.mark.realrepo, pytest.mark.docker]


@pytest.fixture(scope="module")
def snap(tmp_path_factory):
    d = tmp_path_factory.mktemp("self") / "repo"
    s = R.snapshot(ROOT, d, allow_dirty=True)
    return s, d


def test_snapshot_excludes_build_and_records_commit(snap):
    s, d = snap
    assert len(s.commit) == 40 and "uv.lock" in s.lockfiles
    assert not (d / "build").exists() and not (d / ".git").exists()
    assert s.tree_sha256 == R.dir_digest(d)
    assert s.excluded == [], s.excluded     # every exclusion is reported; this repo should need none


def test_static_profile_of_self(snap):
    _, d = snap
    p = profile_static(d)
    assert p.dependency_manager == "uv" and p.import_roots == ["src"] and p.packages == ["crucible"]
    assert p.test_framework == "pytest" and p.version == "0.1.0" and p.requires_python == ">=3.12,<3.13"
    assert p.build_backend == "uv_build"
    req, notes = resolve_requirements(d, p)
    assert "exported from uv.lock (frozen)" in notes and "pyyaml==" in req.lower()
    assert not any(ln.lower().startswith("crucible") for ln in req.splitlines())


def test_docker_baseline_three_runs(snap):
    if not shutil.which("docker") or subprocess.run(["docker", "info"], capture_output=True).returncode:
        pytest.skip("docker not available")
    _, d = snap
    p = profile_static(d)
    p.test_paths = ["tests/unit"]          # bounded: the docker/harbor suites need a daemon inside
    req, _ = resolve_requirements(d, p)
    b = run_baseline(d, p, req, base_image=PY_IMAGE, runs=3, kind="experiment")
    out = ROOT / "build" / "evidence" / "realrepo"
    out.mkdir(parents=True, exist_ok=True)
    (out / "self_baseline.json").write_text(json.dumps({"label": "REAL REPO (self)", **b}, indent=1))
    assert b["status"] == "ok", b
    assert b["n_tests"] >= 80 and len(b["stable_pass"]) >= 50, b
    assert set(b["stable_pass"]).isdisjoint(b["flaky"])
