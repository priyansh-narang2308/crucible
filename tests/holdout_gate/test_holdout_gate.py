"""Phase B2: certification policy, holdout gate and the deterministic decision.

Pure gate tests use synthetic classification lists. The certify() tests run the real
certification code path on the FIXTURE package with a SYNTHETIC FakeJudge (tests/fakes.py);
the same paths run against the Docker verifier in tests/security/test_certify_fixture.py."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import FIX, ROOT, VARIANTS  # noqa: E402
from fakes import FakeJudge  # noqa: E402

from crucible import contract as C  # noqa: E402
from crucible import holdout as H  # noqa: E402
from crucible import policy as PO  # noqa: E402
from crucible.certify import certify  # noqa: E402
from crucible.package import build_task  # noqa: E402

POL = PO.load()
CONTRACT = C.load(FIX / "contract.yaml")


def _r(c, n, **kw):
    return [{"classification": c, "mutant_id": f"{c}{i}", "req": kw.get("req"), "reason": kw.get("reason"),
             "adjudication": kw.get("adj")} for i in range(n)]


def gate(results, executed=True):
    return PO.holdout_gate(results, POL, executed=executed)


# ------------------------------------------------------------------ policy file
def test_policy_loads_and_is_hashed():
    assert len(POL.sha256) == 64 and POL["decision"]["missing_evidence"] == "NOT_RUN"
    assert "holdout_adequacy" in POL["decision"]["mandatory_gates"]


@pytest.mark.parametrize("patch, msg", [
    ("missing_evidence = \"NOT_RUN\"", 'missing_evidence = "PASS"'),
    ('timeout = "invalid"', 'timeout = "ignored"'),
    ("min_detection_share = 0.8", "min_detection_share = 1.5"),
    ('required_trust = "independent_oracle"', 'required_trust = "trust_me"'),
])
def test_policy_rejects_unsafe_values(tmp_path, patch, msg):
    t = (ROOT / "certification.toml").read_text().replace(patch, msg)
    (tmp_path / "c.toml").write_text(t)
    with pytest.raises(PO.PolicyError):
        PO.load(tmp_path / "c.toml")


def test_unapproved_policy_caps():
    assert PO.policy_review_gate(POL, __import__('crucible.team', fromlist=['x']).load()).status == PO.WEAK


# ------------------------------------------------------------------ holdout gate (pure)
def test_full_detection_passes():
    g = gate(_r("attributed", 6, req="R1"))
    assert g.status == PO.PASS and g.evidence["detection_share"] == 1.0


def test_partial_detection_is_weak_with_reasons():
    g = gate(_r("attributed", 2, req="R1") + _r("collateral", 2) + _r("survived", 2, adj="true_miss"))
    assert g.status == PO.WEAK
    assert any("detection share 4/6" in r for r in g.reasons)
    assert any("attributed share 2/6" in r for r in g.reasons)


def test_zero_detection_fails():
    g = gate(_r("survived", 6, adj="true_miss"))
    assert g.status == PO.FAIL and any("zero detection" in r for r in g.reasons)


def test_all_invalid_is_not_run():
    g = gate(_r("invalid", 6, reason="patch_rejected_or_not_applied"))
    assert g.status == PO.NOT_RUN and "invalid share 6/6" in g.reasons[0]


def test_all_unresolved_is_weak_not_pass():
    g = gate(_r("survived", 6))
    assert g.status == PO.WEAK
    assert any("unresolved share 6/6" in r for r in g.reasons)
    assert any("no adjudicated holdout items" in r for r in g.reasons)


def test_empty_holdout_is_not_run():
    assert gate([]).status == PO.NOT_RUN


def test_unexecuted_holdout_is_not_run():
    assert gate(None, executed=False).status == PO.NOT_RUN


def test_small_denominator_is_not_run():
    g = gate(_r("attributed", 4, req="R1"))
    assert g.status == PO.NOT_RUN and "min_valid" in g.reasons[0]


def test_timeouts_are_invalid_not_kills():
    g = gate(_r("invalid", 6, reason="timeout"))
    assert g.status == PO.NOT_RUN and "timeout" in g.reasons[0]
    killed = PO.Policy({**POL.raw, "holdout": {**POL["holdout"], "timeout": "killed"}}, "x", "x")
    assert PO.holdout_gate(_r("invalid", 6, reason="timeout"), killed, executed=True).status == PO.WEAK


def test_permitted_survivors_leave_the_denominator():
    g = gate(_r("attributed", 5, req="R1") + _r("survived", 3, adj="permitted"))
    assert g.status == PO.PASS and g.evidence["counts"]["adjudicated"] == 5


# ------------------------------------------------------------------ decision (pure)
def _g(name, st):
    return PO.Gate(name, st, [f"{name} reason"] if st != PO.PASS else [])


ALL = POL["decision"]["mandatory_gates"]
C2 = {"requirements": [{"id": "R1"}, {"id": "R2"}, {"id": "R3", "mandatory": False}]}


def test_decision_precedence_and_blockers():
    ok = [_g(n, PO.PASS) for n in ALL]
    assert PO.decide(ok, {"R1": "CERTIFIED", "R2": "CERTIFIED", "R3": "WEAK"}, C2, POL) == ("CERTIFIED", [])
    st, why = PO.decide(ok[:-1] + [_g(ALL[-1], PO.WEAK)], {"R1": "CERTIFIED", "R2": "CERTIFIED"}, C2, POL)
    assert st == "WEAK" and why == [f"gate {ALL[-1]} WEAK: {ALL[-1]} reason"]
    st, why = PO.decide(ok[1:], {"R1": "CERTIFIED", "R2": "CERTIFIED"}, C2, POL)        # gate missing
    assert st == "NOT_RUN" and "missing (never executed)" in why[0]
    st, _ = PO.decide(ok[:-1] + [_g(ALL[-1], PO.NOT_RUN)], {"R1": "CERTIFIED", "R2": "WEAK"}, C2, POL)
    assert st == "NOT_RUN"                                                              # NOT_RUN outranks WEAK
    st, why = PO.decide(ok[:-1] + [_g(ALL[-1], PO.NOT_RUN)], {"R1": "NOT_CERTIFIED", "R2": "WEAK"}, C2, POL)
    assert st == "NOT_CERTIFIED" and len(why) == 3                                      # every blocker listed
    st, _ = PO.decide(ok, {"R1": "CERTIFIED"}, C2, POL)
    assert st == "NOT_RUN"                                                              # requirement not evaluated
    assert PO.decide(ok, {"R1": "CERTIFIED", "R2": "CERTIFIED"}, C2, POL) == \
        PO.decide(list(reversed(ok)), {"R2": "CERTIFIED", "R1": "CERTIFIED"}, C2, POL)  # deterministic


def test_trust_gate():
    assert PO.regression_trust_gate(None, POL).status == PO.NOT_RUN
    g = PO.regression_trust_gate({"regression": {"trust_level": "isolated_targetable"}}, POL)
    assert g.status == PO.WEAK and "R-A" in g.reasons[0]
    assert PO.regression_trust_gate({"regression": {"trust_level": "independent_oracle"}}, POL).status == PO.PASS
    assert PO.regression_trust_gate({"regression": {"trust_level": "made_up"}}, POL).status == PO.FAIL


# ------------------------------------------------------------------ freeze integrity (ledger)
def _ledger(tmp_path):
    hd, tests = tmp_path / "h", tmp_path / "root" / "tests"
    hd.mkdir(); tests.mkdir(parents=True)
    (hd / "a.json").write_text("{}")
    (tests / "t.json").write_text("1")
    led = H.HoldoutLedger(tmp_path / "l.jsonl")
    led.seal(hd, {"generator": "g", "operators": ["arith_swap"], "discovery_operators": ["relop_swap"], "seed": 0})
    led.freeze_tests([tests], root=tmp_path / "root", identity={"verifier_image_id": "sha256:aaa"})
    return led, hd, tests


def test_modified_tests_after_freeze_refused(tmp_path):
    led, hd, tests = _ledger(tmp_path)
    (tests / "t.json").write_text("2")
    with pytest.raises(H.HoldoutViolation, match="changed after the freeze"):
        led.score(hd, [tests], lambda n, p: {}, root=tmp_path / "root", identity={"verifier_image_id": "sha256:aaa"})


def test_modified_verifier_after_freeze_refused(tmp_path):
    led, hd, tests = _ledger(tmp_path)
    with pytest.raises(H.HoldoutViolation, match="changed after the freeze"):
        led.score(hd, [tests], lambda n, p: {}, root=tmp_path / "root", identity={"verifier_image_id": "sha256:bbb"})


def test_repair_after_freeze_refused(tmp_path):
    led, hd, tests = _ledger(tmp_path)
    led._append({"event": "repair_iteration", "iteration": 9})
    with pytest.raises(H.HoldoutViolation, match="repair iteration was recorded after"):
        led.score(hd, [tests], lambda n, p: {}, root=tmp_path / "root", identity={"verifier_image_id": "sha256:aaa"})


# ------------------------------------------------------------------ certify() with the fake judge
@pytest.fixture(scope="module")
def pkg():
    return build_task(ROOT / "build" / "fixture-minishop-task-fake", name="crucible-fixture/minishop-fake",
                      repo=FIX / "repo", reference_overlay=VARIANTS / "reference", contract=CONTRACT,
                      regression_ids=["tests/test_cart.py::test_remove"], layer_timeout=20)


def _ref_patch_marker():
    return "SPEND50"


def _run(pkg, tmp_path, failing, **kw):
    j = FakeJudge(CONTRACT, failing, invalid=kw.pop("invalid", None))
    import yaml
    review = yaml.safe_load((FIX / "review.yaml").read_text())
    return certify(task_dir=pkg, contract=CONTRACT, review=review, repo=pkg / "environment" / "repo",
                   reference_overlay=VARIANTS / "reference", twins={}, mutation_files=["shop/cart.py"],
                   judge=j, workdir=tmp_path, seed=7, label="FIXTURE-FAKE", **kw)


def _is_reference(patch):
    from crucible.package import make_patch
    return patch == make_patch(FIX / "repo", VARIANTS / "reference")


def _gate(cert, name):
    return next(g for g in cert["gates"] if g["name"] == name)


def test_certify_full_holdout_detection(pkg, tmp_path):
    cert = _run(pkg, tmp_path, lambda p, m: set() if _is_reference(p) else {"S1a"})
    assert _gate(cert, "holdout_adequacy")["status"] == "PASS"
    assert _gate(cert, "holdout_integrity")["status"] == "PASS"
    # other gates still cap it; without Harbor evidence the Harbor gates are missing -> NOT_RUN
    assert cert["task_status"]["status"] in ("WEAK", "NOT_CERTIFIED", "NOT_RUN")
    assert cert["task_status"]["status"] != "CERTIFIED"
    assert cert["requirements"]["R1"]["holdout_attributed"] == cert["holdout"]["counts"]["generated"]
    assert any("sealed holdout" in r for r in cert["requirements"]["R2"]["reasons"])


def test_certify_zero_detection_is_not_certified(pkg, tmp_path):
    cert = _run(pkg, tmp_path, lambda p, m: set(), adjudication={})
    g = _gate(cert, "holdout_adequacy")
    assert g["status"] in ("WEAK",)                       # unadjudicated survivors: must be adjudicated
    ids = [x["mutant_id"] for x in cert["holdout"]["results"]]
    cert2 = _run(pkg, tmp_path, lambda p, m: set(), adjudication={i: "true_miss" for i in ids})
    assert _gate(cert2, "holdout_adequacy")["status"] == "FAIL"
    assert cert2["task_status"]["status"] == "NOT_CERTIFIED"
    assert any("zero detection" in b for b in cert2["task_status"]["blockers"])


def test_certify_holdout_timeouts_are_not_run(pkg, tmp_path):
    cert = _run(pkg, tmp_path, lambda p, m: {"S1a"},
                invalid=lambda p: "timeout" if p is not None and not _is_reference(p) else None)
    assert _gate(cert, "holdout_adequacy")["status"] == "NOT_RUN"
    assert cert["task_status"]["status"] in ("NOT_RUN", "NOT_CERTIFIED")
    assert cert["task_status"]["status"] != "CERTIFIED"


def test_certify_modified_tests_after_freeze(pkg, tmp_path):
    def tamper(task_dir, identity):
        f = task_dir / "tests" / "hidden" / "expected.json"
        f.write_text(f.read_text() + " ")
    try:
        cert = _run(pkg, tmp_path, lambda p, m: set() if _is_reference(p) else {"S1a"},
                    _tamper_after_freeze=tamper)
    finally:
        f = pkg / "tests" / "hidden" / "expected.json"
        f.write_text(f.read_text().rstrip(" "))
    assert _gate(cert, "holdout_integrity")["status"] == "FAIL"
    assert _gate(cert, "holdout_adequacy")["status"] == "NOT_RUN"
    assert cert["task_status"]["status"] == "NOT_CERTIFIED"


def test_certify_modified_verifier_after_freeze(pkg, tmp_path):
    cert = _run(pkg, tmp_path, lambda p, m: set() if _is_reference(p) else {"S1a"},
                _tamper_after_freeze=lambda t, ident: {**ident, "verifier_image_id": "sha256:swapped"})
    assert _gate(cert, "holdout_integrity")["status"] == "FAIL"
    assert cert["task_status"]["status"] == "NOT_CERTIFIED"


def test_certificate_records_policy_and_gates(pkg, tmp_path):
    cert = _run(pkg, tmp_path, lambda p, m: set() if _is_reference(p) else {"S1a"})
    assert cert["policy"]["sha256"] == POL.sha256
    names = {g["name"] for g in cert["gates"]}
    harbor = {n for n in ALL if n.startswith("harbor_")}
    assert set(ALL) - harbor <= names
    assert not harbor & names                         # no Harbor evidence supplied ...
    assert cert["task_status"]["status"] == "NOT_RUN"  # ... so every Harbor gate is NOT_RUN, never PASS
    for h in harbor:
        assert f"gate {h}: missing (never executed)" in cert["task_status"]["blockers"]
    assert json.loads((Path(cert["run_dir"]) / "certificate.json").read_text())["task_status"] == cert["task_status"]
