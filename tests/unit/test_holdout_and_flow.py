import pytest

from crucible.flow import Artifact, FlowViolation, SealedSet, assemble
from crucible.holdout import (DISCOVERY_OPERATORS, HOLDOUT_OPERATORS, HoldoutLedger, HoldoutViolation,
                              check_operator_disjointness, denominators)

META = {"generator": "procedural", "operators": sorted(HOLDOUT_OPERATORS), "seed": 7}


@pytest.fixture
def world(tmp_path):
    ho = tmp_path / "holdout"
    ho.mkdir()
    (ho / "m1.patch").write_text("-        if self.subtotal() >= minimum:\n+        if self.subtotal() - minimum:\n")
    tests = tmp_path / "scenarios.json"
    tests.write_text('{"scenarios": []}')
    return HoldoutLedger(tmp_path / "ledger.jsonl"), ho, tests


def test_operator_sets_disjoint():
    check_operator_disjointness(DISCOVERY_OPERATORS, HOLDOUT_OPERATORS)
    with pytest.raises(HoldoutViolation):
        check_operator_disjointness({"relop_swap"}, {"relop_swap", "arith_swap"})


def test_happy_path(world):
    led, ho, tests = world
    led.seal(ho, META)
    led.freeze_tests([tests])
    m = led.authorize_scoring(ho, [tests])
    assert "m1.patch" in m["files"]


def test_seal_after_freeze_refused(world):
    led, ho, tests = world
    led.freeze_tests([tests])
    with pytest.raises(HoldoutViolation):
        led.seal(ho, META)


def test_tests_changed_after_freeze_refused(world):
    led, ho, tests = world
    led.seal(ho, META)
    led.freeze_tests([tests])
    tests.write_text('{"scenarios": [1]}')
    with pytest.raises(HoldoutViolation, match="changed after the freeze"):
        led.authorize_scoring(ho, [tests])


def test_holdout_changed_after_seal_refused(world):
    led, ho, tests = world
    led.seal(ho, META)
    led.freeze_tests([tests])
    (ho / "m2.patch").write_text("x")
    with pytest.raises(HoldoutViolation, match="changed since sealing"):
        led.authorize_scoring(ho, [tests])


def test_score_only_once(world):
    led, ho, tests = world
    led.seal(ho, META)
    led.freeze_tests([tests])
    led.authorize_scoring(ho, [tests])
    with pytest.raises(HoldoutViolation, match="already scored"):
        led.authorize_scoring(ho, [tests])


def test_metadata_required(world):
    led, ho, _ = world
    with pytest.raises(HoldoutViolation):
        led.seal(ho, {"generator": "x"})


def test_denominators_report_everything():
    rs = [{"classification": c, "adjudication": a} for c, a in
          [("attributed", None), ("attributed", None), ("collateral", None), ("invalid", None),
           ("survived", "true_miss"), ("survived", None), ("misattributed", None)]]
    d = denominators(rs)
    assert d == {"generated": 7, "invalid": 1, "valid": 6, "killed_attributed": 2, "killed_collateral": 1,
                 "misattributed": 1, "survived_true_miss": 1, "survived_permitted": 0, "unresolved": 1, "killed_any": 4,
                 "adequacy_attributed": "2/5", "unresolved_share": "1/6"}


# ---------------------------------------------------------------- information flow
def test_test_author_cannot_see_reference():
    with pytest.raises(FlowViolation):
        assemble("test_author", [Artifact("reference_patch", "ref", "diff ...")], "{ref}")


def test_repairer_cannot_receive_holdout_kind():
    with pytest.raises(FlowViolation):
        assemble("test_repairer", [Artifact("holdout_artifact", "h", "x")], "{h}")


def test_no_role_receives_judging_set_or_acceptance_examples():
    from crucible.flow import ALLOWED
    for role in ALLOWED:
        for kind in ("judging_set", "acceptance_examples", "expected_values_private"):
            with pytest.raises(FlowViolation):
                assemble(role, [Artifact(kind, "a", "x")], "{a}")


def test_repairer_prompt_leak_by_content(world):
    _, ho, _ = world
    sealed = SealedSet.from_dirs([ho])
    survivor = Artifact("discovery_survivor", "surv",
                        "-        if self.subtotal() >= minimum:\n+        if self.subtotal() - minimum:\n")
    with pytest.raises(FlowViolation, match="sealed content"):
        assemble("test_repairer", [survivor], "Fix tests for:\n{surv}", sealed)


def test_repairer_prompt_leak_by_path(world):
    _, ho, _ = world
    sealed = SealedSet.from_dirs([ho])
    a = Artifact("discovery_survivor", "surv", "harmless", path=str(ho / "m1.patch"))
    with pytest.raises(FlowViolation, match="sealed directory"):
        assemble("test_repairer", [a], "{surv}", sealed)
    with pytest.raises(FlowViolation, match="sealed path"):
        assemble("test_repairer", [Artifact("discovery_survivor", "surv", "see " + str(ho.resolve()))], "{surv}", sealed)


def test_clean_repair_prompt_passes(world):
    _, ho, _ = world
    sealed = SealedSet.from_dirs([ho])
    a = Artifact("discovery_survivor", "surv", "-    return a\n+    return None\n")
    assert "return None" in assemble("test_repairer", [a], "{surv}", sealed)


def test_manifest_rewrite_detected(world):
    import json as _j
    led, ho, tests = world
    led.seal(ho, META)
    led.freeze_tests([tests])
    m = _j.loads((ho / "MANIFEST.json").read_text())
    victim = next(iter(m["files"]))
    (ho / victim).write_text("swapped")
    from crucible.holdout import sha256_file
    m["files"][victim] = sha256_file(ho / victim)
    (ho / "MANIFEST.json").write_text(_j.dumps(m))
    with pytest.raises(HoldoutViolation, match="sealed manifest hash"):
        led.authorize_scoring(ho, [tests])


# ---------------------------------------------------------------- P0 holdout integrity
def test_freeze_hashes_relative_paths_not_names(tmp_path):
    led = HoldoutLedger(tmp_path / "l.jsonl")
    (tmp_path / "a").mkdir(); (tmp_path / "b").mkdir()
    (tmp_path / "a" / "x.json").write_text("1"); (tmp_path / "b" / "x.json").write_text("2")
    d1, files = led.scoring_digest([tmp_path / "a", tmp_path / "b"], tmp_path)
    assert set(files) == {"a/x.json", "b/x.json"}
    (tmp_path / "a" / "x.json").write_text("2"); (tmp_path / "b" / "x.json").write_text("1")
    d2, _ = led.scoring_digest([tmp_path / "a", tmp_path / "b"], tmp_path)
    assert d1 != d2   # swapping same-named files used to hash identically


def test_verifier_identity_is_part_of_the_freeze(world):
    led, ho, tests = world
    led.seal(ho, META)
    led.freeze_tests([tests], identity={"verifier_image_id": "sha256:aaa"})
    with pytest.raises(HoldoutViolation, match="identity"):
        led.authorize_scoring(ho, [tests], identity={"verifier_image_id": "sha256:bbb"})


def test_score_events_resumable_and_idempotent(world):
    led, ho, tests = world
    (ho / "m2.patch").write_text("second")
    led.seal(ho, META)
    led.freeze_tests([tests])
    calls = []

    def crash_on_second(name, path):
        calls.append(name)
        if len(calls) == 2:
            raise RuntimeError("simulated crash")
        return {"item": name, "killed": True}
    with pytest.raises(RuntimeError):
        led.score(ho, [tests], crash_on_second)
    ev = [e["event"] for e in led.events()]
    assert ev == ["seal", "freeze", "score_started", "score_item"]
    calls.clear()
    res = led.score(ho, [tests], lambda n, p: calls.append(n) or {"item": n, "killed": False})
    assert calls == ["m2.patch"]                      # resumed: first item not re-judged
    assert [r["item"] for r in res] == ["m1.patch", "m2.patch"]
    assert [e["event"] for e in led.events()].count("score_completed") == 1
    calls.clear()
    again = led.score(ho, [tests], lambda n, p: calls.append(n))
    assert again == res and calls == []               # idempotent
    tests.write_text("changed")
    with pytest.raises(HoldoutViolation):
        led.score(ho, [tests], lambda n, p: {})


def test_sealed_lines_only_flag_distinguishing_content(tmp_path):
    sealed = SealedSet.from_texts([tmp_path], ["        total = subtotal - discount_amount"])
    ok = Artifact("discovery_survivor", "s", "-        if x >= y:\n+        if x > y:\n        total = subtotal + d\n")
    assert assemble("test_repairer", [ok], "{s}", sealed)
    bad = Artifact("discovery_survivor", "s", "+        total = subtotal - discount_amount\n")
    with pytest.raises(FlowViolation):
        assemble("test_repairer", [bad], "{s}", sealed)
