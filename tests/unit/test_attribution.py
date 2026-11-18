from crucible.attribution import classify, requirement_status

TAGS = {"S1a": ["R1"], "S1b": ["R1"], "S2a": ["R2"], "S2b": ["R2"], "S3a": ["R3"], "SX": ["R1", "R3"]}


def detail(failing=(), reg_fail=(), timed_out=False, no_obs=False):
    scen = {sid: {"pass": sid not in failing, "why": "no observation" if no_obs else "x", "req": t}
            for sid, t in TAGS.items()}
    if no_obs:
        for s in scen.values():
            s["pass"] = False
    reg = {"tests": {"t1": "t1" not in reg_fail, "t2": "t2" not in reg_fail}}
    return {"feature": {"run": {"timed_out": timed_out}, "scenarios": scen}, "regression": reg}


OK = {"patch_ok": 1, "export_ok": 1, "tamper": 0}


def test_attributed_requires_isolation():
    assert classify("m", "R2", OK, detail({"S2a"})).classification == "attributed"


def test_collateral_when_other_requirement_breaks():
    r = classify("m", "R2", OK, detail({"S2a", "S1a"}))
    assert r.classification == "collateral" and r.failing_other == ["S1a"]


def test_collateral_when_regression_breaks():
    assert classify("m", "R2", OK, detail({"S2a"}, reg_fail={"t1"})).classification == "collateral"


def test_misattributed_when_only_others_fail():
    assert classify("m", "R3", OK, detail({"S2a"})).classification == "misattributed"


def test_shared_scenario_alone_never_attributes():
    assert classify("m", "R3", OK, detail({"SX"})).classification == "collateral"


def test_survived_and_invalid():
    assert classify("m", "R1", OK, detail()).classification == "survived"
    assert classify("m", "R1", {**OK, "patch_ok": 0}, detail()).classification == "invalid"
    assert classify("m", "R1", OK, detail(timed_out=True)).classification == "invalid"
    assert classify("m", "R1", OK, detail(no_obs=True)).classification == "invalid"
    assert classify("m", "R1", {**OK, "tamper": 1}, detail({"S1a"})).classification == "invalid"


CONTRACT = {"scenarios": [
    {"id": "S2a", "req": ["R2"], "visibility": "public", "kind": "boundary"},
    {"id": "S2b", "req": ["R2"], "visibility": "public", "kind": "negative"},
    {"id": "S2c", "req": ["R2"], "visibility": "public", "kind": "positive"},
    {"id": "S2d", "req": ["R2"], "visibility": "private", "kind": "positive"}]}


def _d(passes):
    return {"feature": {"scenarios": {k: {"pass": v, "req": ["R2"]} for k, v in passes.items()}}}


REF = _d({"S2a": True, "S2b": True, "S2c": True, "S2d": True})
BASE = _d({"S2a": False, "S2b": False, "S2c": False, "S2d": False})


def _twin(i, c, reviewed=True):
    from crucible.attribution import TwinResult
    return TwinResult(f"t{i}", "R2", c, [], [], [], [], None, reviewed)


def test_status_certified():
    s = requirement_status("R2", CONTRACT, REF, BASE, [_twin(1, "attributed"), _twin(2, "attributed")], {}, True, review_independent=True)
    assert s.status == "CERTIFIED", s.reasons


def test_status_not_certified_on_true_miss():
    tw = [_twin(1, "attributed"), _twin(2, "survived")]
    assert requirement_status("R2", CONTRACT, REF, BASE, tw, {"t2": "true_miss"}, True, review_independent=True).status == "NOT_CERTIFIED"


def test_status_weak_on_collateral_only_or_unreviewed():
    assert requirement_status("R2", CONTRACT, REF, BASE, [_twin(1, "collateral"), _twin(2, "collateral")], {}, True, review_independent=True).status == "WEAK"
    assert requirement_status("R2", CONTRACT, REF, BASE, [_twin(1, "attributed", False), _twin(2, "attributed")], {}, True, review_independent=True).status == "WEAK"


def test_permitted_survivor_does_not_count_as_wrong_twin():
    tw = [_twin(1, "attributed"), _twin(2, "survived")]
    s = requirement_status("R2", CONTRACT, REF, BASE, tw, {"t2": "permitted"}, True, review_independent=True)
    assert s.status == "WEAK" and any("fewer than 2" in r for r in s.reasons)


def test_status_not_certified_when_reference_fails():
    ref = _d({"S2a": False, "S2b": True, "S2c": True, "S2d": True})
    assert requirement_status("R2", CONTRACT, ref, BASE, [_twin(1, "attributed"), _twin(2, "attributed")], {}, True, review_independent=True).status == "NOT_CERTIFIED"


# ---------------------------------------------------------------- P0 witness minimum and task status
def test_collateral_and_misattributed_never_satisfy_minimum():
    tw = [_twin(1, "attributed"), _twin(2, "collateral"), _twin(3, "collateral")]
    s = requirement_status("R2", CONTRACT, REF, BASE, tw, {}, True, review_independent=True)
    assert s.status == "WEAK" and s.counts["witnesses"] == 1
    assert any("have 1" in r for r in s.reasons)


def test_unreviewed_attributed_is_not_a_witness():
    tw = [_twin(1, "attributed"), _twin(2, "attributed", reviewed=False)]
    s = requirement_status("R2", CONTRACT, REF, BASE, tw, {}, True, review_independent=True)
    assert s.status == "WEAK" and s.counts["witnesses"] == 1


def test_misattributed_twin_rejects_requirement():
    tw = [_twin(1, "attributed"), _twin(2, "attributed"), _twin(3, "misattributed")]
    assert requirement_status("R2", CONTRACT, REF, BASE, tw, {}, True, review_independent=True).status == "NOT_CERTIFIED"


def test_judge_error_is_invalid():
    assert classify("m", "R1", {**OK, "judge_error": 1}, detail()).classification == "invalid"


def test_independence_defaults_to_false():
    s = requirement_status("R2", CONTRACT, REF, BASE, [_twin(1, "attributed"), _twin(2, "attributed")], {}, True)
    assert s.status == "WEAK" and any("not independent" in r for r in s.reasons)


def test_holdout_attribution_influences_requirement():
    tw = [_twin(1, "attributed"), _twin(2, "attributed")]
    s = requirement_status("R2", CONTRACT, REF, BASE, tw, {}, True, review_independent=True,
                           holdout_attributed=0, min_holdout_attributed=1)
    assert s.status == "WEAK" and any("sealed holdout" in r for r in s.reasons)
    s = requirement_status("R2", CONTRACT, REF, BASE, tw, {}, True, review_independent=True,
                           holdout_attributed=2, min_holdout_attributed=1)
    assert s.status == "CERTIFIED"
