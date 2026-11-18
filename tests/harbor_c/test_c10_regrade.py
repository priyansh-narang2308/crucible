"""C10 Harbor-native regrade of a recorded trial after the verifier changed."""
from pathlib import Path

from _hc import gate, pytestmark, trial  # noqa: F401
from crucible.harborx import jobs as J


def test_regrade_changes_reward_without_rerunning_agent(evidence):
    src, rg = trial(evidence["oracle"]), trial(evidence["regrade"])
    assert src["reward"] == 1 and rg["reward"] == 0 and rg["reward_valid"]
    assert rg["rewards"]["req_R2"] == 0                      # the changed S2c expectation
    assert rg["agent_ran"] is False and rg["timings"]["agent_execution"] is None
    rf = rg["regraded_from"]
    assert rf["trial_id"] == src["trial_id"] and rf["source_agent_dir_sha256"] == rf["regraded_agent_dir_sha256"]
    assert evidence["regrade"]["source_unchanged"] is True
    assert gate(evidence, "harbor_regrade_evidence")["status"] == "PASS"


def test_original_and_regraded_evidence_both_kept(evidence):
    for k in ("oracle", "regrade"):
        t = trial(evidence[k])
        assert (Path(t["job_dir"]) / t["trial_name"] / "result.json").exists()
    assert evidence["regrade"]["invocation"]["argv"][:3] == ["harbor", "job", "regrade"]
    assert J.tree_digest(Path(evidence["oracle"]["job_dir"])) is not None
