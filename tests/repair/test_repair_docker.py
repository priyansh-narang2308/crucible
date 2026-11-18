"""Phase B4 through the REAL Docker fixture verifier: the repair loop replays the recorded
SYNTHETIC cassette (no model call), rebuilds verifier images with the repaired hidden suite,
revalidates the reference, re-runs discovery, freezes and scores the sealed holdout."""
import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import FIX, ROOT, VARIANTS, docker_ok  # noqa: E402

from crucible import contract as C  # noqa: E402
from crucible import llm as L  # noqa: E402
from crucible.certify import certify  # noqa: E402
from crucible.cli import docker_rebuilder  # noqa: E402
from crucible.judgerun import DockerJudge, build_verifier_image  # noqa: E402
from crucible.package import build_task  # noqa: E402

pytestmark = pytest.mark.docker
OUT = ROOT / "build" / "evidence" / "repair"


@pytest.fixture(scope="module")
def cert():
    if not docker_ok():
        pytest.skip("docker not available")
    contract = C.load(FIX / "contract.yaml")
    task = build_task(OUT / "task", name="crucible-fixture/minishop-repair", repo=FIX / "repo",
                      reference_overlay=VARIANTS / "reference", contract=contract,
                      regression_ids=["tests/test_cart.py::test_remove"], layer_timeout=20)
    img = build_verifier_image(task, "crucible-fixture-repair:test", kind="fixture")
    led = L.CostLedger(OUT / "replay_ledger.jsonl")
    if led.path.exists():
        led.path.unlink()
    prov = L.ReplayProvider(led, L.Cassette(FIX / "repair" / "cassette.json"), model="scripted")
    return certify(task_dir=task, contract=contract, review=yaml.safe_load((FIX / "review.yaml").read_text()),
                   repo=task / "environment" / "repo", reference_overlay=VARIANTS / "reference", twins={},
                   mutation_files=["shop/cart.py"], judge=DockerJudge(img["tag"], timeout_env=20, kind="fixture"),
                   workdir=OUT, seed=20261118, label="FIXTURE",
                   repair={"llm": prov, "author_id": "scripted:repair-fixture", "rebuild": docker_rebuilder(task, OUT / "builds" / Path(str(img["image_id"])[-12:]),
                                                                    "crucible-fixture-repair", "fixture", 20)})


def test_docker_repair_loop_executes(cert):
    r = cert["repair"]
    assert r["executed"] and not r["live_model_calls"]
    it1 = r["iterations"][0]
    assert it1["accepted"] == ["S1f_cent_rounding", "S1g_save10_empty_cart"]
    assert it1["killed_by_repair"] == ["d-cart-const_perturb-008"]
    assert it1["reference_revalidation"]["reward"] == 1
    assert r["decision"] == "stop: no valid scenario proposed"
    left = [x["mutant_id"] for x in cert["discovery"]["results"] if x["classification"] == "survived"]
    assert left == ["d-cart-const_perturb-000"]                        # equivalent mutant: needs adjudication


def test_docker_repair_freeze_after_repair_and_holdout_scored(cert):
    ev = [e["event"] for e in cert["ledger"]]
    assert ev.index("seal") < ev.index("repair_iteration") < ev.index("freeze") < ev.index("score_started")
    assert cert["holdout"]["counts"]["generated"] > 0
    assert cert["verifier_identity"]["verifier_image_id"].startswith("sha256:")


def test_docker_repair_task_status_is_explained(cert):
    assert cert["task_status"]["status"] != "CERTIFIED"
    assert cert["task_status"]["blockers"]
    (Path(cert["run_dir"]) / "summary.json").write_text(json.dumps(
        {"status": cert["task_status"]["status"], "blockers": cert["task_status"]["blockers"]}, indent=1))
