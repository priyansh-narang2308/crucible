"""C9 invalid rewards, through real Harbor trials whose verifier misbehaves on purpose.
Crucible is stricter than Harbor where Harbor accepts a reward Crucible cannot trust."""
import pytest

from _hc import pytestmark  # noqa: F401


@pytest.fixture(scope="module")
def inv(experiments):
    return experiments("invalid-reward")


@pytest.mark.parametrize("case,exc", [("no-reward-file", "RewardFileNotFoundError"),
                                      ("malformed-json", "VerifierOutputParseError"),
                                      ("empty-file", "RewardFileEmptyError")])
def test_harbor_and_crucible_both_reject(inv, case, exc):
    r = inv[case]
    assert r["exception_type"] == exc and r["harbor_reward_valid"] is False
    assert r["reward_valid"] is False and r["outcome"] == "invalid" and r["error_category"] == "verifier"


@pytest.mark.parametrize("case", ["out-of-range", "missing-reward-key"])
def test_crucible_rejects_what_harbor_accepts(inv, case):
    r = inv[case]
    assert r["harbor_reward_valid"] is True            # Harbor 0.26.0 accepts this
    assert r["reward_valid"] is False and r["outcome"] == "invalid"   # Crucible does not


def test_invalid_reward_never_counts_as_pass(inv):
    assert all(v["outcome"] != "pass" for k, v in inv.items() if not k.startswith("_"))
