"""Phase C pre-flight 1: certification-policy approval is a recorded act by a registered human
approver, bound to the policy content hash. Pure tests; the registries here are test registries
(the shipped team.toml has only placeholders, so the shipped policy stays WEAK)."""
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import ROOT  # noqa: E402

from crucible import policy as PO  # noqa: E402
from crucible import team as T  # noqa: E402

TEAM = """
[rules]
placeholder_prefix = "UNASSIGNED"
policy_approver_role = "policy_approver"
[[member]]
id = "ana"
kind = "human"
roles = ["policy_approver"]
[[member]]
id = "ben"
kind = "human"
roles = ["contract_reviewer"]
[[member]]
id = "UNASSIGNED-1"
kind = "human"
roles = ["policy_approver"]
[[agent]]
id = "model:x"
kind = "model"
roles = ["policy_approver"]
"""


@pytest.fixture
def env(tmp_path):
    pol_p = tmp_path / "certification.toml"
    shutil.copy(ROOT / "certification.toml", pol_p)
    (tmp_path / "team.toml").write_text(TEAM)
    return pol_p, T.load(tmp_path / "team.toml")


def _approve(pol_p, reg, who, action="approve"):
    pol = PO.load(pol_p)
    return PO.PolicyApprovals(pol.approvals_path, reg).record(pol, who=who, action=action)


def test_shipped_policy_is_not_approved():
    g = PO.policy_review_gate(PO.load(), T.load())
    assert g.status == PO.WEAK and "no eligible approval" in g.reasons[0]


def test_registered_approver_passes(env):
    pol_p, reg = env
    e = _approve(pol_p, reg, "ana")
    assert e["policy_content_sha256"] == PO.load(pol_p).content_sha256 and e["when"]
    g = PO.policy_review_gate(PO.load(pol_p), reg)
    assert g.status == PO.PASS and g.evidence["eligible_approvers"] == ["ana"]


@pytest.mark.parametrize("who,why", [("mallory", "not in team.toml"), ("UNASSIGNED-1", "placeholder"),
                                     ("model:x", "not a human"), ("ben", "lacks role policy_approver")])
def test_ineligible_approvers_rejected(env, who, why):
    pol_p, reg = env
    with pytest.raises(PO.ApprovalError, match=why):
        _approve(pol_p, reg, who)
    assert PO.policy_review_gate(PO.load(pol_p), reg).status == PO.WEAK


def test_changing_a_threshold_invalidates_approval_and_keeps_history(env):
    pol_p, reg = env
    _approve(pol_p, reg, "ana")
    pol_p.write_text(pol_p.read_text().replace("min_valid = 5", "min_valid = 4"))
    g = PO.policy_review_gate(PO.load(pol_p), reg)
    assert g.status == PO.WEAK and g.evidence["stale_approvals"] == ["ana"]
    assert g.evidence["history_entries"] == 1                          # history preserved
    _approve(pol_p, reg, "ana")
    assert PO.policy_review_gate(PO.load(pol_p), reg).status == PO.PASS
    assert len(PO.PolicyApprovals(PO.load(pol_p).approvals_path, reg).entries()) == 2


def test_comment_only_edit_does_not_invalidate(env):
    pol_p, reg = env
    _approve(pol_p, reg, "ana")
    pol_p.write_text(pol_p.read_text() + "\n# a comment\n")
    assert PO.policy_review_gate(PO.load(pol_p), reg).status == PO.PASS


def test_revocation(env):
    pol_p, reg = env
    _approve(pol_p, reg, "ana")
    _approve(pol_p, reg, "ana", "revoke")
    assert PO.policy_review_gate(PO.load(pol_p), reg).status == PO.WEAK


def test_approver_who_loses_role_no_longer_counts(env, tmp_path):
    pol_p, reg = env
    _approve(pol_p, reg, "ana")
    (tmp_path / "team.toml").write_text(TEAM.replace('roles = ["policy_approver"]\n[[member]]\nid = "ben"',
                                                     'roles = []\n[[member]]\nid = "ben"'))
    g = PO.policy_review_gate(PO.load(pol_p), T.load(tmp_path / "team.toml"))
    assert g.status == PO.WEAK and any("lacks role" in r for r in g.reasons)


def test_declared_approval_in_policy_file_is_refused(env):
    pol_p, _ = env
    pol_p.write_text(pol_p.read_text().replace('approvals_log = "policy_approvals.jsonl"',
                                               'approvals_log = "policy_approvals.jsonl"\nstatus = "approved"\napproved_by = ["ana"]'))
    with pytest.raises(PO.PolicyError, match="never declared"):
        PO.load(pol_p)


def test_tampered_history_fails_the_gate(env):
    pol_p, reg = env
    _approve(pol_p, reg, "ana", "revoke")
    _approve(pol_p, reg, "ana")
    log = PO.load(pol_p).approvals_path
    lines = log.read_text().splitlines()
    e = json.loads(lines[0]); e["who"] = "ben"                         # rewrite an earlier entry
    log.write_text(json.dumps(e, sort_keys=True) + "\n" + lines[1] + "\n")
    g = PO.policy_review_gate(PO.load(pol_p), reg)
    assert g.status == PO.FAIL and "chain broken" in g.reasons[0]
    # Known limit (documented in the risk register): removing the LAST entry leaves a valid
    # prefix. The log is committed to Git, which is the external anchor for its tail.
