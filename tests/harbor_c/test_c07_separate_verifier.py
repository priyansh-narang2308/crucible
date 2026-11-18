"""C7 verification runs in Harbor's separate, no-network verifier environment."""
import json
from pathlib import Path

from _hc import gate, pytestmark, trial  # noqa: F401


def test_separate_mode_and_offline(evidence):
    assert gate(evidence, "harbor_separate_verifier")["status"] == "PASS"
    for k in ("oracle", "nop"):
        t = trial(evidence[k])
        assert t["verifier_mode"] == "separate"
        det = json.loads((Path(t["job_dir"]) / t["trial_name"] / "verifier" / "crucible_result.json").read_text())
        net = det["verifier_network"]
        assert net["https_example"].startswith("blocked") and net["http_ip"].startswith("blocked")


def test_verifier_reconstructs_from_patch(evidence):
    t = trial(evidence["oracle"])
    det = json.loads((Path(t["job_dir"]) / t["trial_name"] / "verifier" / "crucible_result.json").read_text())
    assert det["patch"]["present"] and det["patch"]["applied"] and det["patch"]["export_ok"]
    assert "src/depquota/quota.py" in det["patch"]["summary"] and "src/depquota/errors.py" in det["patch"]["summary"]
