"""END-TO-END through the CLI on the FIXTURE: profile (+3x Docker baseline) -> package (regression
ids from the baseline) -> review log -> certify (real verifier image) -> report. The review is
re-recorded from fixtures/minishop/review.yaml and stays NON-INDEPENDENT, so the expected
outcome is never CERTIFIED (NOT_RUN without Harbor evidence)."""
import json

import pytest
import yaml

from crucible.cli import main
from conftest import FIX, REPO, ROOT, VARIANTS, docker_ok

pytestmark = [pytest.mark.docker]


@pytest.fixture(scope="module")
def e2e(tmp_path_factory):
    if not docker_ok():
        pytest.skip("docker not available")
    w = tmp_path_factory.mktemp("e2e")
    prof = w / "profile.json"
    assert main(["profile", str(REPO), "--baseline", "--out", str(prof)]) == 0
    task = ROOT / "build" / "e2e-fixture-task"
    assert main(["package", "--repo", str(REPO), "--contract", str(FIX / "contract.yaml"),
                 "--reference", str(VARIANTS / "reference"), "--out", str(task),
                 "--name", "crucible-fixture/e2e-minishop", "--profile", str(prof)]) == 0
    rv = yaml.safe_load((FIX / "review.yaml").read_text())
    log = w / "review.jsonl"
    who = rv["reviewer"]["id"]
    for sid, v in rv["verdicts"].items():
        assert main(["review", "--log", str(log), "--contract", str(FIX / "contract.yaml"), "--who", who,
                     "--action", "scenario_verdict", "--data", json.dumps({"scenario": sid, **v})]) == 0
    for alt in rv.get("alt_readings", []):
        assert main(["review", "--log", str(log), "--contract", str(FIX / "contract.yaml"), "--who", who,
                     "--action", "alt_reading", "--data", json.dumps(alt)]) == 0
    twins = {"twin_R2_gt": "R2", "twin_R1_ignore_unknown": "R1", "twin_R1_round_down": "R1",
             "twin_R3_stack": "R3", "twin_all_double_discount": "R1"}
    for t in twins:
        assert main(["review", "--log", str(log), "--contract", str(FIX / "contract.yaml"), "--who", who,
                     "--action", "twin_review", "--data", json.dumps({"twin": t, "verdict": "wrong_as_targeted"})]) == 0
    (w / "twins.yaml").write_text(yaml.safe_dump({"twins": {t: {"target": r, "path": str(VARIANTS / t)}
                                                            for t, r in twins.items()}}))
    wd = w / "certify"
    rc = main(["certify", "--task", str(task), "--contract", str(FIX / "contract.yaml"),
               "--reference", str(VARIANTS / "reference"), "--twins", str(w / "twins.yaml"),
               "--review-log", str(log), "--mutate", "shop/cart.py", "--workdir", str(wd),
               "--kind", "fixture", "--label", "FIXTURE", "--seed", "20261118",
               "--image", "crucible-fixture-e2e:test"])
    cert_p = next((wd / "runs").glob("*/certificate.json"))
    assert main(["report", "--cert", str(cert_p), "--out", str(w / "report")]) == 0
    out = ROOT / "build" / "evidence" / "e2e"
    out.mkdir(parents=True, exist_ok=True)
    (out / "certificate.json").write_text(cert_p.read_text())
    (out / "report.md").write_text((w / "report" / "report.md").read_text())
    # same task through the CLI repair path (offline replay of the SYNTHETIC cassette; no model call)
    wd2 = w / "certify-repair"
    rc2 = main(["certify", "--task", str(task), "--contract", str(FIX / "contract.yaml"),
                "--reference", str(VARIANTS / "reference"), "--twins", str(w / "twins.yaml"),
                "--review-log", str(log), "--mutate", "shop/cart.py", "--workdir", str(wd2),
                "--kind", "fixture", "--label", "FIXTURE", "--seed", "20261118",
                "--image", "crucible-fixture-e2e:test", "--run-id", "repair",
                "--repair-replay", str(FIX / "repair" / "cassette.json"), "--model", "scripted",
                "--repair-author", "scripted:repair-fixture"])
    cert2 = json.loads((wd2 / "runs" / "repair" / "certificate.json").read_text())
    (out / "certificate_repair.json").write_text(json.dumps(cert2, indent=1, sort_keys=True))
    return {"rc": rc, "cert": json.loads(cert_p.read_text()), "profile": json.loads(prof.read_text()), "task": task,
            "rc2": rc2, "cert2": cert2}


def test_profile_baseline_feeds_regression_ids(e2e):
    b = e2e["profile"]["baseline"]
    assert b["status"] == "ok" and b["runs"] == 3 and not b["flaky"]
    ids = json.loads((e2e["task"] / "tests" / "crucible" / "regression_ids.json").read_text())
    assert ids == b["stable_pass"] and len(ids) == 4


def test_certify_through_cli_is_not_certified(e2e):
    c = e2e["cert"]
    assert e2e["rc"] == 1                                    # non-zero unless CERTIFIED
    assert c["reference"]["reward"] == 1 and c["base"]["reward"] == 0
    assert c["task_status"]["status"] == "NOT_RUN"          # no --harbor-evidence: Harbor gates missing
    assert c["harbor"] is None
    assert c["review"]["ok"] and c["review"]["independent"] is False
    assert c["provenance"]["repository"]["commit"] and c["verifier_identity"]["judge_kind"] == "fixture"


def test_cli_gates_explain_every_blocker(e2e):
    c = e2e["cert"]
    gates = {g["name"]: g["status"] for g in c["gates"]}
    assert gates["policy_review"] == "WEAK" and gates["review_independence"] == "WEAK"
    assert gates["regression_trust"] == "WEAK" and gates["holdout_integrity"] == "PASS"
    assert all(b.startswith(("gate ", "requirement ")) for b in c["task_status"]["blockers"])


def test_cli_repair_replay_path(e2e):
    c = e2e["cert2"]
    assert e2e["rc2"] == 1
    assert c["repair"]["executed"] and c["repair"]["live_model_calls"] is False
    assert c["repair"]["iterations"][0]["killed_by_repair"] == ["d-cart-const_perturb-008"]
    assert c["contract_changed_by_repair"] is True
    assert c["task_status"]["status"] == "NOT_CERTIFIED"          # repaired scenarios are not yet reviewed
    assert any("different contract version" in e for e in c["review"]["errors"])
    ind = c["review"]["independence"]
    assert ind["authors"] == ["agent:claude-opus-5-5-session", "scripted:repair-fixture"]
