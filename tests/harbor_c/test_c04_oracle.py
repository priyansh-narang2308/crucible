"""C4 Harbor oracle agent earns a valid reward of exactly 1."""
from _hc import gate, pytestmark, trial  # noqa: F401


def test_oracle_reward_1(evidence):
    t = trial(evidence["oracle"])
    assert t["agent"] == "oracle" and t["reward"] == 1 and t["reward_valid"] and t["harbor_reward_valid"]
    assert t["rewards"]["scen_pass"] == t["rewards"]["scen_total"] == 10
    assert gate(evidence, "harbor_oracle_success")["status"] == "PASS"
    assert evidence["oracle"]["job_id"] and t["trial_id"]


def test_oracle_invocation_is_argv(evidence):
    inv = evidence["oracle"]["invocation"]
    assert inv["argv"][:2] == ["harbor", "run"] and "-a" in inv["argv"] and inv["returncode"] == 0
    assert "ANTHROPIC_API_KEY" not in " ".join(inv["argv"])
