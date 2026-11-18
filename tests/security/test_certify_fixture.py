"""End-to-end generation-time certification on the FIXTURE through the real verifier image."""
import json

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
    return certify(task_dir=task_dir, contract=contract, review=review, repo=REPO,
                   reference_overlay=VARIANTS / "reference", twins=twins, mutation_files=["shop/cart.py"],
                   judge=DockerJudge(verifier_image, timeout_env=20), workdir=ROOT / "build" / "evidence" / "certify",
                   seed=20261118, controls=controls)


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
    assert ev == ["seal", "freeze", "score"]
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
    assert "fewer than 2 valid twins" in cert["requirements"]["R2"]["reasons"]
    assert st == {"R1": "WEAK", "R2": "WEAK", "R3": "WEAK"}
