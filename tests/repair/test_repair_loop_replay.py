"""Phase B4: bounded repair loop, offline. The repairer is the ReplayProvider replaying
fixtures/minishop/repair/cassette.json (SYNTHETIC, hand-written answers bound to their exact
prompts by scripts/record_repair_cassette.py). The judge is the SYNTHETIC FakeJudge; the same
loop runs against the real Docker verifier in tests/repair/test_repair_docker.py."""
import hashlib
import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import FIX, ROOT, VARIANTS  # noqa: E402
from fakes import FakeJudge  # noqa: E402

from crucible import contract as C  # noqa: E402
from crucible import llm as L  # noqa: E402
from crucible import policy as PO  # noqa: E402
from crucible.certify import certify  # noqa: E402
from crucible.flow import FlowViolation, SealedSet  # noqa: E402
from crucible.package import build_task, make_patch, rebuild_hidden_suite  # noqa: E402
from crucible.repair import build_packet, parse_proposals  # noqa: E402

CONTRACT = C.load(FIX / "contract.yaml")
CASSETTE = FIX / "repair" / "cassette.json"
REF_PATCH = make_patch(FIX / "repo", VARIANTS / "reference")
EQUIV = "Decimal('0.02')"                                    # quantum 0.01 -> 0.02 (equivalent)
SAVE10_MIN = """"SAVE10": (Decimal("0.10"), Decimal('0.01'))"""


def failing(patch, scen):
    if patch == REF_PATCH:
        return {"S1f_bad"} & set(scen)                         # only the deliberately bad scenario
    if EQUIV in patch:
        return set()
    if SAVE10_MIN in patch:
        return {"S1g_save10_empty_cart"} & set(scen)
    return {"S1a"}


@pytest.fixture(scope="module")
def pkg():
    return build_task(ROOT / "build" / "fixture-minishop-task-repair", name="crucible-fixture/minishop-repair",
                      repo=FIX / "repo", reference_overlay=VARIANTS / "reference", contract=CONTRACT,
                      regression_ids=["tests/test_cart.py::test_remove"], layer_timeout=20)


def _rebuild(pkg, root):
    def rb(contract, k, att):
        t = rebuild_hidden_suite(pkg, contract, root / f"iter{k}{att}" / "task")
        return t, FakeJudge(contract, failing)
    return rb


def _cert(pkg, tmp_path, llm, policy=None, run_id="r"):
    review = yaml.safe_load((FIX / "review.yaml").read_text())
    return certify(task_dir=pkg, contract=CONTRACT, review=review, repo=pkg / "environment" / "repo",
                   reference_overlay=VARIANTS / "reference", twins={}, mutation_files=["shop/cart.py"],
                   judge=FakeJudge(CONTRACT, failing), workdir=tmp_path, seed=20261118, label="FIXTURE-FAKE",
                   run_id=run_id, policy=policy,
                   repair={"llm": llm, "rebuild": _rebuild(pkg, tmp_path / "builds"), "author_id": "scripted:repair-fixture"})


def _replay(tmp_path):
    led = L.CostLedger(tmp_path / "replay_ledger.jsonl")
    return L.ReplayProvider(led, L.Cassette(CASSETTE), model="scripted"), led


@pytest.fixture(scope="module")
def replayed(pkg, tmp_path_factory):
    td = tmp_path_factory.mktemp("replay")
    prov, led = _replay(td)
    return _cert(pkg, td, prov), led


def test_cassette_is_scripted_not_model_output():
    data = json.loads(CASSETTE.read_text())
    assert data and all(v["source"] == "scripted" and v["role"] == "test_repairer" for v in data.values())


def test_loop_executes_and_kills_a_survivor(replayed):
    cert, _ = replayed
    r = cert["repair"]
    assert r["executed"] and r["live_model_calls"] is False and r["provider"] == "ReplayProvider"
    it1, it2 = r["iterations"]
    assert it1["survivors_before"] == ["d-cart-const_perturb-000", "d-cart-const_perturb-008"]
    assert it1["accepted"] == ["S1f_cent_rounding", "S1g_save10_empty_cart"]
    assert it1["killed_by_repair"] == ["d-cart-const_perturb-008"]
    assert it1["reference_revalidation"]["reward"] == 1
    assert it2["survivors_before"] == ["d-cart-const_perturb-000"]
    assert r["decision"] == "stop: no valid scenario proposed"
    assert cert["contract_changed_by_repair"] is True
    final = yaml.safe_load((Path(cert["run_dir"]).parent.parent / "builds" / "iter1a" / "task" / "evidence"
                            / "contract.yaml").read_text())
    assert {"S1f_cent_rounding", "S1g_save10_empty_cart"} <= {s["id"] for s in final["scenarios"]}


def test_iterations_are_recorded_with_hashes(replayed):
    cert, led = replayed
    run = Path(cert["run_dir"])
    for it in cert["repair"]["iterations"]:
        k = it["iteration"]
        assert it["prompt_sha256"] == hashlib.sha256((run / "repair" / f"iter{k}_prompt.md").read_bytes()).hexdigest()
        assert it["output_sha256"] == hashlib.sha256((run / "repair" / f"iter{k}_output.md").read_bytes()).hexdigest()
    assert json.loads((run / "repair" / "iterations.json").read_text()) == cert["repair"]["iterations"]
    assert all(e["live"] is False and e["usd"] == 0 for e in led.entries())
    assert len(led.entries()) == 2


def test_ledger_order_seal_repair_freeze_score(replayed):
    cert, _ = replayed
    ev = [e["event"] for e in cert["ledger"]]
    assert ev[0] == "seal"
    assert ev[1:3] == ["repair_iteration", "repair_iteration"]
    assert ev[3] == "freeze" and ev[4] == "score_started" and ev[-1] == "score_completed"


def test_holdout_never_reaches_repair_prompts(replayed):
    cert, _ = replayed
    run = Path(cert["run_dir"])
    prompts = "\n".join(p.read_text() for p in (run / "repair").glob("iter*_prompt.md"))
    hold = run / "holdout"
    items = [json.loads(p.read_text()) for p in hold.glob("h-*.json")]
    assert items
    for it in items:
        for ln in it["changed_lines"]:
            if len(ln.strip()) >= 12:
                assert ln.strip() not in prompts
    assert "h-cart" not in prompts and str(hold) not in prompts


def test_holdout_scored_against_repaired_tests(replayed):
    cert, _ = replayed
    assert cert["verifier_identity"]["verifier_image_id"] != FakeJudge(CONTRACT, failing).image_id
    assert any(g["name"] == "holdout_integrity" and g["status"] == "PASS" for g in cert["gates"])


def test_repaired_contract_invalidates_the_old_review(replayed):
    cert, _ = replayed
    assert any("different contract version" in e for e in cert["review"]["errors"])
    assert cert["task_status"]["status"] == "NOT_CERTIFIED"
    assert "scripted:repair-fixture" in cert["review"]["independence"]["authors"]   # repairer is an author
    lin = json.loads((Path(cert["run_dir"]) / "authorship.json").read_text())       # lineage for later review
    assert lin["authors"] == cert["review"]["independence"]["authors"]
    assert lin["derived_from"]["added_authors"] == ["scripted:repair-fixture"]


def test_bounded_by_policy(pkg, tmp_path):
    pol = PO.load()
    one = PO.Policy({**pol.raw, "repair": {"max_iterations": 1}}, pol.sha256, pol.path)
    prov, _ = _replay(tmp_path)
    cert = _cert(pkg, tmp_path, prov, policy=one)
    assert len(cert["repair"]["iterations"]) == 1
    assert cert["repair"]["decision"] == "stop: max_iterations=1 reached"
    zero = PO.Policy({**pol.raw, "repair": {"max_iterations": 0}}, pol.sha256, pol.path)
    cert = _cert(pkg, tmp_path, _replay(tmp_path)[0], policy=zero, run_id="r0")
    assert cert["repair"]["iterations"] == [] and "max_iterations=0" in cert["repair"]["decision"]


def test_replay_miss_is_an_error_never_a_live_call(pkg, tmp_path):
    empty = tmp_path / "empty.json"
    empty.write_text("{}")
    prov = L.ReplayProvider(L.CostLedger(tmp_path / "l.jsonl"), L.Cassette(empty))
    with pytest.raises(L.ReplayMiss):
        _cert(pkg, tmp_path, prov)


def _scripted(tmp_path, answers):
    return L.ScriptedProvider(L.CostLedger(tmp_path / "s.jsonl"), {"test_repairer": answers},
                              L.Cassette(tmp_path / "scripted.json"))


def test_scenario_failing_on_reference_is_rejected(pkg, tmp_path):
    bad = """```yaml
- id: S1f_bad
  req: [R1]
  visibility: private
  kind: positive
  steps:
    - {call: "shop.cart:Cart", bind: c}
    - {call: "$c.total", observe: total}
  expect: {total: {value: {$decimal: "1.00"}}}
```"""
    cert = _cert(pkg, tmp_path, _scripted(tmp_path, [bad]))
    (it,) = cert["repair"]["iterations"]
    assert it["rejected"] == [{"id": "S1f_bad", "reason": "fails on the reference implementation"}]
    assert it["decision"] == "stop: every proposed scenario fails on the reference"
    assert cert["contract_changed_by_repair"] is False


def test_invalid_proposals_are_rejected():
    out = """```yaml
- {id: S1a, req: [R1], visibility: private, kind: positive, steps: [], expect: {}}
- {id: S9_pub, req: [R1], visibility: public, kind: positive, steps: [], expect: {}}
- {id: S9_two, req: [R1, R2], visibility: private, kind: positive, steps: [], expect: {}}
- {id: S9_noreq, req: [R9], visibility: private, kind: positive, steps: [], expect: {}}
- {id: S9_bad, req: [R1], visibility: private, kind: positive, steps: [], expect: {}}
```"""
    acc, rej = parse_proposals(out, CONTRACT)
    assert acc == []
    reasons = {r["id"]: r["reason"] for r in rej}
    assert reasons["S1a"] == "id already exists"
    assert reasons["S9_pub"] == "repaired scenarios must be private"
    assert "exactly one" in reasons["S9_two"] and "exactly one" in reasons["S9_noreq"]
    assert "contract invalid" in reasons["S9_bad"]
    assert parse_proposals("no block here", CONTRACT)[1][0]["reason"].startswith("unparseable")


def test_survivor_matching_sealed_content_is_withheld():
    surv = [{"mutant_id": "d1", "operator": "x", "line": 1, "_diff": "-a = 1\n+a = compute_secret_total(x)\n"},
            {"mutant_id": "d2", "operator": "x", "line": 2, "_diff": "-b = 1\n+b = 2\n"}]
    sealed = SealedSet.from_texts([Path("/sealed")], ["a = compute_secret_total(x)"])
    prompt, inc, withheld = build_packet(CONTRACT, surv, sealed)
    assert inc == ["d2"] and withheld[0]["mutant_id"] == "d1"
    assert "compute_secret_total" not in prompt


def test_sealed_content_anywhere_in_packet_is_refused():
    leaky = {**CONTRACT, "non_goals": CONTRACT["non_goals"] + ["holdout: return compute_secret_total(x)"]}
    sealed = SealedSet.from_texts([Path("/sealed")], ["return compute_secret_total(x)"])
    with pytest.raises(FlowViolation):
        build_packet(leaky, [], sealed)


def test_repair_cannot_change_agent_visible_instruction(pkg, tmp_path):
    pub = {**CONTRACT, "scenarios": CONTRACT["scenarios"] + [{**CONTRACT["scenarios"][0], "id": "S1z"}]}
    with pytest.raises(ValueError, match="instruction"):
        rebuild_hidden_suite(pkg, pub, tmp_path / "x")
