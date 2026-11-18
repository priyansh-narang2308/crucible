"""C14 Harbor evidence feeds the certificate; missing evidence is NOT_RUN, never PASS."""
import copy
import json

import yaml

from _hc import WORK, pytestmark  # noqa: F401
from crucible import contract as C
from crucible.harborx import gates as HG
from crucible.policy import load


def test_every_harbor_gate_passes_on_real_evidence(evidence):
    st = {g["name"]: g["status"] for g in evidence["gates"]}
    assert all(st[n] == "PASS" for n in HG.HARBOR_GATES + HG.OPTIONAL_GATES), st
    o = next(g for g in evidence["gates"] if g["name"] == "harbor_oracle_success")
    assert o["evidence"]["job_id"] and o["evidence"]["trial_id"] and o["evidence"]["job_dir"]


def test_harbor_gates_are_mandatory_in_policy():
    assert set(HG.HARBOR_GATES) <= set(load()["decision"]["mandatory_gates"])


def test_tampered_evidence_fails_gates(evidence):
    ev = copy.deepcopy(evidence)
    ev["oracle"]["trials"][0].update(reward=0, outcome="fail")
    ev["nop"]["trials"][0].update(reward=1, outcome="pass")
    st = {g.name: g.status for g in HG.all_gates(ev)}
    assert st["harbor_oracle_success"] == "FAIL" and st["harbor_nop_rejection"] == "FAIL"
    ev2 = {k: v for k, v in evidence.items() if k not in ("oracle_repeat", "nop_repeat")}
    assert {g.name: g.status for g in HG.all_gates(ev2)}["harbor_reproducibility"] == "NOT_RUN"


def test_certificate_with_and_without_harbor(evidence, built):
    import run_phase_c_harbor as R
    cert = R.certify_with_harbor(built["task"], WORK, evidence, WORK.name)
    st = {g["name"]: g["status"] for g in cert["gates"]}
    assert all(st[n] == "PASS" for n in HG.HARBOR_GATES)
    assert cert["task_status"]["status"] != "CERTIFIED"          # policy, review, R-A still block
    assert any("regression_trust" in b for b in cert["task_status"]["blockers"])
    assert cert["harbor"]["jobs"]["oracle"]["job_id"] == evidence["oracle"]["job_id"]
    from crucible.certify import certify
    from crucible.judgerun import DockerJudge
    c = C.load(R.DQ / "contract.yaml")
    bare = certify(task_dir=built["task"], contract=c, review=yaml.safe_load((R.DQ / "review.yaml").read_text()),
                   repo=built["task"] / "environment" / "repo", reference_overlay=R.DQ / "variants" / "reference",
                   twins={}, mutation_files=["src/depquota/quota.py"],
                   judge=DockerJudge(f"crucible-fixture-depquota-verifier:{WORK.name}", timeout_env=60, kind="fixture"),
                   workdir=WORK / "certify-noharbor", seed=1, label="SYNTHETIC FIXTURE", run_id="noharbor")
    assert bare["harbor"] is None and bare["task_status"]["status"] in ("NOT_RUN", "NOT_CERTIFIED")
    for n in HG.HARBOR_GATES:
        assert f"gate {n}: missing (never executed)" in bare["task_status"]["blockers"]
    (WORK / "certificate_summary.json").write_text(json.dumps(
        {"with_harbor": cert["task_status"], "without_harbor": bare["task_status"]}, indent=1))
