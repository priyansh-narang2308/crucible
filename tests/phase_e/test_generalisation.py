"""Phase E readiness: the analyser and discovery on repositories they were not built around."""
from pathlib import Path

import pytest

from crucible import discover as D
from crucible import intel as I

ROOT = Path(__file__).resolve().parents[2]
FX = ROOT / "fixtures"


def test_lendlib_discovery_unchanged_so_approvals_stay_valid():
    # F2/F3 approvals are bound to this exact discovery record
    assert D.discover(I.analyse(FX / "lendlib" / "repo"))["discovery_sha256"].startswith("8bb13edd8942")


def test_subscript_and_inplace_writes_count_as_mutation():
    v = I.analyse(FX / "minishop" / "repo")["views"]
    assert set(v["mutators"]) == {"Cart.add", "Cart.remove"}
    assert set(v["queries"]) == {"Cart.subtotal", "Cart.total"}


def test_no_junk_candidates_from_aggregates_or_bare_verbs():
    d = D.discover(I.analyse(FX / "minishop" / "repo"))
    assert d["candidates"] == [] and d["recommended"] is None


def _manual(**over):
    m = {"title": "Coupon codes", "summary": "Percentage and fixed coupons applied to the cart total.",
         "refs": ["shop/cart.py:23"], "adds": ["new operation", "rounding", "error type"],
         "author": "human:project-owner",
         "scores": {k: {"score": 4, "why": "test"} for k in D.CRITERIA}}
    m.update(over)
    return m


def test_manual_candidate_ranked_and_labelled():
    d = D.discover(I.analyse(FX / "minishop" / "repo"), [_manual()])
    assert d["ranking"] == ["M1"] and d["recommended"] == "M1"
    c = d["candidates"][0]
    assert c["detector"] == "manual" and c["author"] == "human:project-owner" and c["total"] == 32
    assert "manual" in d["generated_by"]


@pytest.mark.parametrize("bad", [
    {"refs": ["shop/nope.py:1"]},
    {"refs": ["shop/cart.py"]},
    {"author": ""},
    {"scores": {"practical_relevance": {"score": 4, "why": "x"}}},
    {"scores": {k: {"score": 9, "why": "x"} for k in D.CRITERIA}},
])
def test_manual_candidate_without_evidence_refused(bad):
    with pytest.raises(D.ManualCandidateError):
        D.discover(I.analyse(FX / "minishop" / "repo"), [_manual(**bad)])
