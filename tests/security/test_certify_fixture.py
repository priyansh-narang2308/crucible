"""End-to-end generation-time certification on the FIXTURE through the real verifier image."""
import json
from pathlib import Path

import pytest
import yaml

from crucible.certify import certify
from crucible.judgerun import DockerJudge
from conftest import FIX, REPO, ROOT, VARIANTS

pytestmark = pytest.mark.docker


@pytest.fixture(scope="module")
def cert(task_dir, verifier_image, contract):
    review = yaml.safe_load((FIX / "review.yaml").read_text())
    twins = {
        "twin_R2_gt": ("R2", VARIANTS / "twin_R2_gt", True),
        "twin_R1_ignore_unknown": ("R1", VARIANTS / "twin_R1_ignore_unknown", True),
        "twin_R1_round_down": ("R1", VARIANTS / "twin_R1_round_down", True),
        "twin_R3_stack": ("R3", VARIANTS / "twin_R3_stack", True),
        "twin_all_double_discount": ("R1", VARIANTS / "twin_all_double_discount", True),
    }
    controls = {  # deliberately mislabelled: proves the classifier refuses credit to the wrong requirement
        "control_R2_gt_labelled_R3": ("R3", VARIANTS / "twin_R2_gt")}
    return certify(task_dir=task_dir, contract=contract, review=review,
                   repo=task_dir / "environment" / "repo",
                   reference_overlay=VARIANTS / "reference", twins=twins, mutation_files=["shop/cart.py"],
                   judge=DockerJudge(verifier_image, timeout_env=20, kind="fixture"), workdir=ROOT / "build" / "evidence" / "certify",
                   seed=20261118, controls=controls, label="FIXTURE")


def test_reference_and_base(cert):
    assert cert["reference"]["reward"] == 1 and cert["base"]["reward"] == 0


def test_twin_classes(cert):
    c = {t["twin_id"]: t["classification"] for t in cert["twins"]}
    assert c["twin_R2_gt"] == "attributed"
    assert c["twin_R1_ignore_unknown"] == "attributed"
    assert c["twin_R3_stack"] == "attributed"
    assert c["twin_R1_round_down"] == "attributed"
    assert c["twin_all_double_discount"] == "collateral"
    ctl = {t["twin_id"]: t["classification"] for t in cert["controls"]}
    assert ctl["control_R2_gt_labelled_R3"] == "misattributed"
    assert "control_R2_gt_labelled_R3" not in c


def test_holdout_lifecycle_and_full_counts(cert):
    ev = [e["event"] for e in cert["ledger"]]
    n_items = cert["holdout"]["counts"]["generated"]
    assert ev == ["seal", "freeze", "score_started"] + ["score_item"] * n_items + ["score_completed"]
    for part in ("discovery", "holdout"):
        n = cert[part]["counts"]
        assert n["generated"] == n["invalid"] + n["valid"]
        assert n["valid"] == (n["killed_attributed"] + n["killed_collateral"] + n["misattributed"]
                              + n["survived_true_miss"] + n["survived_permitted"] + n["unresolved"])


def test_non_independent_review_caps_status(cert):
    for q, s in cert["requirements"].items():
        assert s["status"] != "CERTIFIED"   # fixture review is self-authored
        assert "contract review not independent of the contract author" in s["reasons"]


def test_expected_statuses_on_fixture(cert):
    st = {q: s["status"] for q, s in cert["requirements"].items()}
    # R2 has one hand-written twin (twin_R2_gt) -> below min_twins=2 -> WEAK regardless of review
    assert any(r.startswith("fewer than 2 reviewed, isolated attributed witnesses (have 1")
               for r in cert["requirements"]["R2"]["reasons"])
    assert st == {"R1": "WEAK", "R2": "WEAK", "R3": "WEAK"}
    # Phase C: no Harbor evidence is supplied on this Docker-judge path, so the mandatory Harbor
    # gates are missing -> NOT_RUN (never CERTIFIED, never silently WEAK)
    assert cert["task_status"]["status"] == "NOT_RUN"
    assert "gate harbor_oracle_success: missing (never executed)" in cert["task_status"]["blockers"]


def test_collateral_twin_is_not_a_witness(cert):
    # twin_all_double_discount targets R1 but is collateral: R1 has 2 attributed twins, not 3
    assert cert["requirements"]["R1"]["twin_counts"]["witnesses"] == 2
    assert cert["requirements"]["R1"]["twin_counts"]["collateral"] == 1


def test_certificate_carries_residuals_provenance_and_flow(cert):
    ids = {r["id"] for r in cert["residuals"]}
    assert {"R-A", "R-B", "R-G"} <= ids
    prov = cert["provenance"]["repository"]
    assert len(prov["commit"]) == 40 and prov["subpath"].endswith("fixtures/minishop/repo")
    assert cert["verifier_identity"]["verifier_image_id"].startswith("sha256:")
    assert cert["package_leak_scan"] == []
    assert (Path(cert["run_dir"]) / "repair_packet.md").exists()


def test_completed_run_is_never_overwritten(cert, task_dir, contract):
    from crucible.certify import CertifyError
    with pytest.raises(CertifyError, match="refusing to overwrite"):
        certify(task_dir=task_dir, contract=contract, review={}, repo=REPO, reference_overlay=VARIANTS / "reference",
                twins={}, mutation_files=[], judge=lambda p: None, workdir=Path(cert["run_dir"]).parents[1],
                run_id=cert["run_id"])
