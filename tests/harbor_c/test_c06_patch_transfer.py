"""C6 the agent's patch is exported, collected by Harbor and identical to the solution."""
import hashlib
from pathlib import Path

from _hc import gate, pytestmark, trial  # noqa: F401
from crucible.harborx.gates import patches_equivalent


def test_patch_collected_and_complete(evidence, built):
    t = trial(evidence["oracle"])
    p = Path(t["job_dir"]) / t["trial_name"] / \
        "artifacts" / "crucible_out" / "agent.patch"
    exported = p.read_text()
    assert patches_equivalent(
        exported, (built["task"] / "solution" / "reference.patch").read_text())
    for f in ("src/depquota/quota.py", "src/depquota/errors.py"):
        assert f"diff --git a/{f} b/{f}" in exported
    rec = (p.parent / "agent.patch.sha256").read_text().split()[0]
    assert rec == hashlib.sha256(p.read_bytes()).hexdigest()
    assert gate(evidence, "harbor_artifact_collection")["status"] == "PASS"


def test_equivalence_rejects_a_different_change(built):
    ref = (built["task"] / "solution" / "reference.patch").read_text()
    assert not patches_equivalent(ref.replace(
        "> self.limit", ">= self.limit"), ref)


def test_nop_exports_empty_patch(evidence):
    t = trial(evidence["nop"])
    p = Path(t["job_dir"]) / t["trial_name"] / \
        "artifacts" / "crucible_out" / "agent.patch"
    assert p.exists() and p.read_text().strip() == ""
