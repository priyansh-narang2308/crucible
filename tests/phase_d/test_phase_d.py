"""Phase D unit tests: repository intelligence, discovery, extended contract validation,
twin generation, and the private-guard substring fix. Pure Python, no Docker, no models."""
import copy
import json
from pathlib import Path

import pytest

from crucible import contract as C
from crucible import discover as D
from crucible import intel as I
from crucible import projections as PJ
from crucible import twingen as TG

ROOT = Path(__file__).resolve().parents[2]
FX = ROOT / "fixtures" / "lendlib"


@pytest.fixture(scope="module")
def intel():
    return I.analyse(FX / "repo")


@pytest.fixture(scope="module")
def disc(intel):
    return D.discover(intel)


def test_intel_is_deterministic(intel):
    assert I.analyse(FX / "repo")["intel_sha256"] == intel["intel_sha256"]


def test_intel_finds_loan_state_machine(intel):
    sm = {m["enum"]: m for m in intel["views"]["state_machines"]}
    assert sm["LoanStatus"]["states"] == ["ACTIVE", "RETURNED", "LOST"]
    assert "LendingService.mark_lost" in sm["LoanStatus"]["entered_by"]["LOST"]


def test_intel_refs_point_at_real_lines(intel):
    for m in intel["views"]["state_machines"]:
        path, line = m["ref"].rsplit(":", 1)
        assert (FX / "repo" / path).exists() and int(line) > 0


def test_discovery_ranks_3_to_5_with_rejections(disc):
    assert 3 <= len(disc["ranking"]) <= 5
    rej = [c for c in disc["candidates"] if c["rejected"]]
    assert rej, "rejections must be recorded"
    assert all(c["rejected"] for c in rej)
    assert disc["recommended"] in disc["ranking"]


def test_discovery_scores_have_reasons(disc):
    for cand in disc["candidates"]:
        assert set(cand["scores"]) == set(disc["criteria"]) if isinstance(disc["criteria"], list) else True
        for crit, v in cand["scores"].items():
            assert 1 <= v["score"] <= 5 and v["why"], (cand["id"], crit)


def test_approval_chain(tmp_path, disc):
    log = tmp_path / "a.jsonl"
    D.record_approval(log, disc, disc["recommended"], "human:x", "ok")
    assert D.approved(log, disc) == disc["recommended"]
    other = dict(disc, discovery_sha256="0" * 64)
    assert D.approved(log, other) is None


def test_contract_f3_valid():
    c = C.load(FX / "contract_F3.yaml")
    assert C.validate(c).errors == []
    assert C.validate_extended(c).errors == []


def test_contradiction_detected():
    c = C.load(FX / "contract_F3.yaml")
    bad = copy.deepcopy(c)
    dup = copy.deepcopy(bad["scenarios"][0])
    dup["id"] = "SX"
    k = next(iter(dup["expect"]))
    dup["expect"][k] = {"exc": "lendlib.errors.NotFound"}
    bad["scenarios"].append(dup)
    assert any("contradict" in e for e in C.validate_extended(bad).errors)


def test_contract_refused_without_approval(disc):
    c = C.load(FX / "contract_F3.yaml")
    errs = C.validate_extended(c, discovery=disc, approved_candidate=None).errors
    assert any("approval" in e for e in errs)


def test_wrong_candidate_refused(disc):
    c = C.load(FX / "contract_F3.yaml")
    errs = C.validate_extended(c, approved_candidate="F2").errors
    assert any("approved candidate" in e for e in errs)


def test_twins_generate_and_differ(tmp_path):
    ref = FX / "variants_F3" / "reference"
    specs = TG.load_specs(FX / "twins_F3.json")
    m = TG.generate(ref, specs, tmp_path)
    assert m["n"] == len(specs) >= 5
    base = (ref / "src/lendlib/service.py").read_text()
    for s in specs:
        assert (tmp_path / s.twin_id / s.file).read_text() != base
    assert {s.population for s in specs} == {"discovery", "holdout"}


def test_twin_anchor_must_be_unique(tmp_path):
    ref = FX / "variants_F3" / "reference"
    bad = TG.TwinSpec("x", "R1", "src/lendlib/service.py", "self", "this", "ambiguous")
    with pytest.raises(TG.TwinSpecError):
        TG.generate(ref, [bad], tmp_path)


def test_repair_did_not_remove_scenarios():
    v1 = {s["id"] for s in C.load(FX / "contract_F3.v1.yaml")["scenarios"]}
    v2 = {s["id"] for s in C.load(FX / "contract_F3.yaml")["scenarios"]}
    assert v1 < v2


def test_private_guard_ignores_substring_of_public_line():
    c = C.load(FX / "contract_F3.yaml")
    g = PJ.private_guard(c)
    pub = {ln.strip() for s in c["scenarios"] if s.get("visibility") == "public"
           for ln in C.render_scenario(s).splitlines()}
    assert not any(ln in p for ln in g["lines"] for p in pub)
    assert g["ids"] and "S4f" in g["ids"]


def test_private_guard_still_catches_private_line():
    c = C.load(FX / "contract_F3.yaml")
    g = PJ.private_guard(c)
    assert g["lines"], "F3 has private-only step lines"
    assert PJ.private_hits("prompt ... " + g["lines"][0], g)


def test_multiple_approvals_coexist(tmp_path, disc):
    log = tmp_path / "a.jsonl"
    D.record_approval(log, disc, "F3", "human:x", "first")
    D.record_approval(log, disc, "F2", "human:x", "second")
    assert D.approvals(log, disc) == {"F2", "F3"}
    assert D.approvals(log, dict(disc, discovery_sha256="0" * 64)) == set()


@pytest.mark.parametrize("feature", ["F2", "F3"])
def test_feature_contracts_valid_and_grounded(feature):
    c = C.load(FX / f"contract_{feature}.yaml")
    assert C.validate(c).errors == []
    assert C.grounding(c, FX / "repo" / "src").errors == []
    assert C.validate_extended(c, approved_candidate=feature).errors == []


def test_f2_twins_generate(tmp_path):
    specs = TG.load_specs(FX / "twins_F2.json")
    assert TG.generate(FX / "variants_F2" / "reference", specs, tmp_path)["n"] == 8
    assert {s.target for s in specs} == {"R1", "R2", "R3", "R4"}
