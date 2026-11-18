"""C5 Harbor nop agent (unchanged base) earns a valid reward of exactly 0."""
from _hc import gate, pytestmark, trial  # noqa: F401


def test_nop_reward_0(evidence):
    t = trial(evidence["nop"])
    assert t["agent"] == "nop" and t["reward"] == 0 and t["reward_valid"]
    assert t["rewards"]["reg_pass"] == t["rewards"]["reg_total"]          # base keeps existing tests green
    assert gate(evidence, "harbor_nop_rejection")["status"] == "PASS"


def test_wrong_twin_rejected(evidence):
    t = trial(evidence["extra"]["twin_R2_gt"])
    assert t["reward"] == 0 and t["rewards"]["req_R2"] == 0 and t["reward_valid"]
