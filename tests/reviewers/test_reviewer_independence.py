"""Phase B3: reviewer identity, computed independence and conflict handling. Pure; the
registries below are test registries, the shipped team.toml contains only placeholders."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import FIX, ROOT  # noqa: E402

from crucible import contract as C  # noqa: E402
from crucible import team as T  # noqa: E402
from crucible.review import ReviewError, ReviewLog, reviewer_ids_of  # noqa: E402

CONTRACT = C.load(FIX / "contract.yaml")
H = C.sha256_of(CONTRACT)

TEAM = f"""
[rules]
reviewer_kind = "human"
reviewer_role = "contract_reviewer"
adjudicator_role = "adjudicator"
placeholder_prefix = "UNASSIGNED"
[[member]]
id = "ana"
kind = "human"
roles = ["contract_reviewer", "adjudicator"]
[[member]]
id = "ben"
kind = "human"
roles = ["contract_reviewer"]
[[member]]
id = "cy"
kind = "human"
roles = ["engineer"]
[[member]]
id = "dee"
kind = "human"
roles = ["contract_reviewer", "adjudicator"]
[[member]]
id = "UNASSIGNED-1"
kind = "human"
roles = ["contract_reviewer", "adjudicator"]
[[agent]]
id = "model:claude-sonnet-5-5"
kind = "model"
roles = ["contract_author", "contract_reviewer"]
[[contract]]
task_id = "minishop-discount-codes"
sha256 = "{H}"
authors = ["dee"]
[[assignment]]
member = "ben"
tasks = ["some-other-task"]
"""


@pytest.fixture
def reg(tmp_path):
    p = tmp_path / "team.toml"
    p.write_text(TEAM)
    return T.load(p)


def _ind(reg, ids, **kw):
    return T.assess_independence(reg, CONTRACT, H, ids, **kw)


def test_shipped_registry_has_only_placeholders():
    reg = T.load()
    humans = [m for m in reg.raw["member"] if m["kind"] == "human"]
    assert humans and all(reg.is_placeholder(m["id"]) for m in humans)
    assert _ind(reg, [m["id"] for m in humans])["independent"] is False


def test_independence_is_computed(reg):
    assert _ind(reg, ["ana"])["status"] == "PASS"
    r = _ind(reg, ["dee"])                                     # the author
    assert r["status"] == "WEAK" and "authored this contract" in r["reasons"][0]
    assert "placeholder" in _ind(reg, ["UNASSIGNED-1"])["reasons"][0]
    assert "not a human" in _ind(reg, ["model:claude-sonnet-5-5"])["reasons"][0]
    assert "lacks role" in _ind(reg, ["cy"])["reasons"][0]
    assert "not assigned" in _ind(reg, ["ben"])["reasons"][0]
    assert "not in team.toml" in _ind(reg, ["mallory"])["reasons"][0]
    assert _ind(reg, [])["status"] == "NOT_RUN"


def test_unknown_authorship_is_not_run(reg):
    other = {**CONTRACT, "summary": CONTRACT["summary"] + " (edited)"}
    r = T.assess_independence(reg, other, C.sha256_of(other), ["ana"])
    assert r["status"] == "NOT_RUN" and "authorship" in r["reasons"][0]


def test_authorship_file_adds_authors(reg, tmp_path):
    other = {**CONTRACT, "summary": CONTRACT["summary"] + " (gen)"}
    a = tmp_path / "authorship.json"
    a.write_text(json.dumps({"contract_sha256": C.sha256_of(other), "authors": ["ana"]}))
    r = T.assess_independence(reg, other, C.sha256_of(other), ["ana"], authorship_file=a)
    assert r["status"] == "WEAK" and "authored" in r["reasons"][0]


def test_caller_cannot_declare_independence(reg, tmp_path):
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg)
    with pytest.raises(ReviewError, match="computed"):
        log.record(contract=CONTRACT, who="dee", action="note", independent=True)
    # a static review.yaml claiming independence is ignored: only its identity counts
    assert reviewer_ids_of({"reviewer": {"id": "dee", "independent": True}}) == ["dee"]
    assert _ind(reg, reviewer_ids_of({"reviewer": {"id": "dee", "independent": True}}))["independent"] is False


def test_unregistered_reviewer_refused(reg, tmp_path):
    with pytest.raises(ReviewError, match="not an identity"):
        ReviewLog(tmp_path / "r.jsonl", registry=reg).record(contract=CONTRACT, who="mallory", action="note")


def test_entries_record_identity_time_hash_decision(reg, tmp_path):
    e = ReviewLog(tmp_path / "r.jsonl", registry=reg).record(contract=CONTRACT, who="ana", action="scenario_verdict",
                                                             scenario="S1a", verdict="agree")
    assert e["who"] == "ana" and e["when"] and e["contract_sha256"] == H and e["verdict"] == "agree"
    assert "independent" not in e


def _all_agree(log, who):
    for s in CONTRACT["scenarios"]:
        log.record(contract=CONTRACT, who=who, action="scenario_verdict", scenario=s["id"], verdict="agree")


def test_conflicts_are_preserved_and_block(reg, tmp_path):
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg)
    _all_agree(log, "ana")
    log.record(contract=CONTRACT, who="ben", action="scenario_verdict", scenario="S2a", verdict="disagree",
               reason="threshold should be exclusive")
    r = log.to_review(CONTRACT)
    assert r["verdicts"]["S2a"]["verdict"] == "conflict"
    (c,) = r["conflicts"]
    assert c["resolved"] is False and {v["who"] for v in c["verdicts"]} == {"ana", "ben"}
    rv = C.validate_review(CONTRACT, r)
    assert not rv.ok and any("conflict" in e for e in rv.errors)


def test_explicit_adjudication_resolves_and_keeps_history(reg, tmp_path):
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg)
    _all_agree(log, "ana")
    log.record(contract=CONTRACT, who="ben", action="scenario_verdict", scenario="S2a", verdict="disagree")
    with pytest.raises(ReviewError, match="may not adjudicate"):     # the contract author cannot adjudicate
        log.record(contract=CONTRACT, who="dee", action="resolution", of="scenario_verdict", target="S2a",
                   decision="agree")
    with pytest.raises(ReviewError, match="may not adjudicate"):     # placeholder cannot adjudicate
        log.record(contract=CONTRACT, who="UNASSIGNED-1", action="resolution", of="scenario_verdict",
                   target="S2a", decision="agree")
    log.record(contract=CONTRACT, who="ana", action="resolution", of="scenario_verdict", target="S2a",
               decision="agree", reason="contract text says >=")
    r = log.to_review(CONTRACT)
    assert r["verdicts"]["S2a"]["verdict"] == "agree"
    (c,) = r["conflicts"]
    assert c["resolved"] and len(c["verdicts"]) == 2 and c["resolution"]["by"] == "ana"
    assert C.validate_review(CONTRACT, r).ok


def test_new_vote_after_resolution_reopens_conflict(reg, tmp_path):
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg)
    _all_agree(log, "ana")
    log.record(contract=CONTRACT, who="ben", action="scenario_verdict", scenario="S2a", verdict="disagree")
    log.record(contract=CONTRACT, who="ana", action="resolution", of="scenario_verdict", target="S2a", decision="agree")
    log.record(contract=CONTRACT, who="ben", action="scenario_verdict", scenario="S2a", verdict="disagree",
               reason="still disagree")
    assert log.to_review(CONTRACT)["verdicts"]["S2a"]["verdict"] == "conflict"


def test_twin_and_survivor_conflicts(reg, tmp_path):
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg)
    log.record(contract=CONTRACT, who="ana", action="twin_review", twin="t1", verdict="wrong_as_targeted")
    log.record(contract=CONTRACT, who="ben", action="twin_review", twin="t1", verdict="not_wrong")
    assert log.reviewed_twins(CONTRACT) == set()                     # conflict: not a witness
    log.record(contract=CONTRACT, who="ana", action="survivor_adjudication", item="m1", verdict="permitted")
    log.record(contract=CONTRACT, who="ben", action="survivor_adjudication", item="m1", verdict="true_miss")
    assert log.adjudications(CONTRACT) == {}                         # unresolved, so not adjudicated
    assert len(log.to_review(CONTRACT)["conflicts"]) == 2


def test_same_reviewer_may_change_own_verdict(reg, tmp_path):
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg)
    log.record(contract=CONTRACT, who="ana", action="twin_review", twin="t1", verdict="not_wrong")
    log.record(contract=CONTRACT, who="ana", action="twin_review", twin="t1", verdict="wrong_as_targeted")
    assert log.reviewed_twins(CONTRACT) == {"t1"}


def test_independent_full_review_lists_reviewer(reg, tmp_path):
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg)
    _all_agree(log, "ana")
    log.record(contract=CONTRACT, who="ben", action="scenario_verdict", scenario="S1a", verdict="agree")
    r = log.to_review(CONTRACT)
    assert r["reviewer"]["ids"] == ["ana"]                            # ben did not review every scenario
    assert _ind(reg, r["reviewer"]["ids"])["independent"] is True


def test_requirement_cannot_be_certified_without_independent_review():
    from crucible.attribution import requirement_status
    ok_ref = {"feature": {"scenarios": {s["id"]: {"pass": True} for s in CONTRACT["scenarios"]}}}
    base = {"feature": {"scenarios": {s["id"]: {"pass": False} for s in CONTRACT["scenarios"]}}}
    from crucible.attribution import TwinResult
    tw = [TwinResult(f"t{i}", "R2", "attributed", [], [], [], [], None, True) for i in range(2)]
    s = requirement_status("R2", CONTRACT, ok_ref, base, tw, {}, True, review_independent=False)
    assert s.status == "WEAK"


def test_tampered_log_is_detected(reg, tmp_path):
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg)
    _all_agree(log, "ana")
    lines = (tmp_path / "r.jsonl").read_text().splitlines()
    (tmp_path / "r.jsonl").write_text("\n".join(lines[:3] + lines[4:]) + "\n")   # silently drop a verdict
    with pytest.raises(ReviewError, match="chain broken"):
        log.to_review(CONTRACT)


def test_repaired_contract_inherits_authors_plus_repairer(reg):
    child = {**CONTRACT, "scenarios": CONTRACT["scenarios"] + [{**CONTRACT["scenarios"][3], "id": "S9_new"}]}
    sha = C.sha256_of(child)
    assert T.assess_independence(reg, child, sha, ["ana"])["status"] == "NOT_RUN"      # unknown without lineage
    r = T.assess_independence(reg, child, sha, ["ana"], derived_from=(H, ["model:claude-sonnet-5-5"]))
    assert r["authors"] == ["dee", "model:claude-sonnet-5-5"] and r["status"] == "PASS"
    r = T.assess_independence(reg, child, sha, ["ana"], derived_from=(H, ["ana"]))       # ana repaired it
    assert r["status"] == "WEAK" and "authored" in r["reasons"][0]


# ---------------------------------------------- Phase C pre-flight 2: adjudication authorship
def _conflict(log, contract):
    for s in contract["scenarios"]:
        log.record(contract=contract, who="ana", action="scenario_verdict", scenario=s["id"], verdict="agree")
    log.record(contract=contract, who="ben", action="scenario_verdict", scenario="S2a", verdict="disagree")


def test_authorship_json_author_cannot_adjudicate_original(reg, tmp_path):
    other = {**CONTRACT, "summary": CONTRACT["summary"] + " (gen)"}
    a = tmp_path / "authorship.json"
    a.write_text(json.dumps({"contract_sha256": C.sha256_of(other), "authors": ["ana"]}))
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg, authorship_file=a)
    _conflict(log, other)
    with pytest.raises(ReviewError, match="authored this contract"):
        log.record(contract=other, who="ana", action="resolution", of="scenario_verdict", target="S2a", decision="agree")


def test_unknown_authorship_blocks_adjudication(reg, tmp_path):
    other = {**CONTRACT, "summary": CONTRACT["summary"] + " (unknown)"}
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg)
    _conflict(log, other)
    with pytest.raises(ReviewError, match="authorship is unknown"):
        log.record(contract=other, who="ana", action="resolution", of="scenario_verdict", target="S2a", decision="agree")


def test_resolution_requires_registry(tmp_path):
    with pytest.raises(ReviewError, match="registry"):
        ReviewLog(tmp_path / "r.jsonl").record(contract=CONTRACT, who="x", action="resolution",
                                               of="scenario_verdict", target="S2a", decision="agree")


def _repaired():
    return {**CONTRACT, "scenarios": CONTRACT["scenarios"] + [{**CONTRACT["scenarios"][3], "id": "S9_rep"}]}


def test_parent_author_cannot_adjudicate_repaired_contract(reg, tmp_path):
    child = _repaired()
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg, derived_from=(H, ["model:claude-sonnet-5-5"]))
    _conflict(log, child)
    with pytest.raises(ReviewError, match="authored this contract"):     # dee authored the parent
        log.record(contract=child, who="dee", action="resolution", of="scenario_verdict", target="S2a", decision="agree")
    log.record(contract=child, who="ana", action="resolution", of="scenario_verdict", target="S2a", decision="agree")
    assert log.to_review(child)["verdicts"]["S2a"]["verdict"] == "agree"


def test_repairer_cannot_adjudicate_repaired_contract(reg, tmp_path):
    child = _repaired()
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg, derived_from=(H, ["ana"]))       # ana repaired it
    _conflict(log, child)
    with pytest.raises(ReviewError, match="authored this contract"):
        log.record(contract=child, who="ana", action="resolution", of="scenario_verdict", target="S2a", decision="agree")


def test_certification_lineage_file_drives_adjudication(reg, tmp_path):
    """The authorship.json that certify writes for a repaired contract is enough for a later
    review session to exclude both parent author and repairer."""
    child = _repaired()
    lineage = tmp_path / "authorship.json"
    authors = T.contract_authors(reg, C.sha256_of(child), None, (H, ["ben"]))
    lineage.write_text(json.dumps({"contract_sha256": C.sha256_of(child), "authors": authors}))
    assert authors == ["ben", "dee"]
    log = ReviewLog(tmp_path / "r.jsonl", registry=reg, authorship_file=lineage)
    for s in child["scenarios"]:
        log.record(contract=child, who="ana", action="scenario_verdict", scenario=s["id"], verdict="agree")
    log.record(contract=child, who="dee", action="scenario_verdict", scenario="S2a", verdict="disagree")
    for who in ("ben", "dee"):
        with pytest.raises(ReviewError, match="authored"):
            log.record(contract=child, who=who, action="resolution", of="scenario_verdict", target="S2a",
                       decision="agree")
