"""C3 dependency-bearing environment built and used by Harbor (pyproject + pinned humanize)."""
import json
from pathlib import Path

from _hc import gate, pytestmark, trial  # noqa: F401


def test_environment_built_under_harbor(evidence):
    assert gate(evidence, "harbor_environment_build")["status"] == "PASS"
    t = trial(evidence["oracle"])
    assert t["timings"]["environment_setup"] and t["exception_type"] is None


def test_pinned_dependency_installed_in_both_images(built):
    for ctx in ("environment", "tests"):
        req = (built["task"] / ctx / "requirements.crucible.txt").read_text().split()
        assert "humanize==4.9.0" in req
        assert "requirements.crucible.txt" in (built["task"] / ctx / "Dockerfile").read_text()
    assert built["manifest"]["environment"]["import_roots"] == ["src"]


def test_dependency_import_works_in_harbor_verifier(evidence):
    t = trial(evidence["oracle"])
    det = json.loads((Path(t["job_dir"]) / t["trial_name"] / "verifier" / "crucible_result.json").read_text())
    iso = det["regression"]["isolated"]
    assert iso["tests/test_quota.py::test_describe_uses_installed_humanize"]["pass"] is True
    assert t["rewards"]["reg_pass"] == t["rewards"]["reg_total"] == 4     # incl. the humanize test
    assert t["rewards"]["req_R1"] == 1                                    # R1 scenarios call humanize
