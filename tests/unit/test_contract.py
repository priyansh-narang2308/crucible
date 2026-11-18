import copy

from crucible import contract as C
from conftest import FIX, REPO


def test_fixture_contract_is_valid(contract):
    r = C.validate(contract)
    assert r.ok, r.errors


def test_grounding_against_repo(contract):
    r = C.grounding(contract, REPO)
    assert r.ok, r.errors


def test_grounding_rejects_wrong_status(contract):
    c = copy.deepcopy(contract)
    c["interfaces"].append({"symbol": "shop.cart:Cart.apply_coupon", "status": "existing"})
    assert any("not found in repo" in e for e in C.grounding(c, REPO).errors)


def test_examples_shared_verbatim_with_instruction(contract):
    ins = C.render_instruction(contract)
    assert C.instruction_contains_examples(contract, ins) == []
    pub = [s for s in contract["scenarios"] if s["visibility"] == "public"]
    priv = [s for s in contract["scenarios"] if s["visibility"] == "private"]
    assert all(f"Example {s['id']}" in ins for s in pub)
    assert not any(f"Example {s['id']}" in ins for s in priv)


def test_hidden_suite_split_keeps_expectations_out_of_scenarios(contract):
    scen, exp = C.hidden_suite(contract)
    assert all("expect" not in s for s in scen["scenarios"])
    assert set(exp) == {s["id"] for s in contract["scenarios"]}


def _without(contract, sid):
    c = copy.deepcopy(contract)
    c["scenarios"] = [s for s in c["scenarios"] if s["id"] != sid]
    return c


def test_requires_boundary_example(contract):
    c = _without(contract, "S2a")
    errs = C.validate(c).errors
    assert any("R2: needs >=1 explicit boundary" in e for e in errs)


def test_requires_private_scenario(contract):
    c = copy.deepcopy(contract)
    c["scenarios"] = [s for s in c["scenarios"] if not (s["req"] == ["R3"] and s["visibility"] == "private")]
    assert any("R3: needs >=1 private" in e for e in C.validate(c).errors)


def test_requires_non_goals(contract):
    c = copy.deepcopy(contract)
    c["non_goals"] = []
    assert any("non_goals" in e for e in C.validate(c).errors)


def test_undeclared_interface_rejected(contract):
    c = copy.deepcopy(contract)
    c["scenarios"][0]["steps"][2]["call"] = "$c.secret_method"
    assert any("not a declared interface" in e for e in C.validate(c).errors)


def test_expectation_needs_observing_step(contract):
    c = copy.deepcopy(contract)
    c["scenarios"][0]["expect"]["ghost"] = {"value": 1}
    assert any("no observing step" in e for e in C.validate(c).errors)


def _review(contract, **over):
    rv = {"contract_sha256": C.sha256_of(contract),
          "verdicts": {s["id"]: {"verdict": "agree"} for s in contract["scenarios"]},
          "alt_readings": [{"req": "R2", "reading": "threshold is strict (> 50.00)", "resolution": "refuted_by:S2a"}],
          "human": [{"who": "team", "when": "2026-11-18", "action": "spot-check R2 values"}]}
    rv.update(over)
    return rv


def test_review_clean(contract):
    assert C.validate_review(contract, _review(contract)).ok


def test_review_bound_to_contract_hash(contract):
    assert not C.validate_review(contract, _review(contract, contract_sha256="0" * 64)).ok


def test_review_unresolved_alternative_reading_blocks(contract):
    rv = _review(contract, alt_readings=[{"req": "R1", "reading": "codes case-insensitive", "resolution": "ambiguous"}])
    assert any("unresolved alternative reading" in e for e in C.validate_review(contract, rv).errors)


def test_review_disagreement_blocks(contract):
    rv = _review(contract)
    rv["verdicts"]["S1e"] = {"verdict": "disagree", "reason": "rounding mode not stated"}
    assert not C.validate_review(contract, rv).ok
