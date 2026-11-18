"""C12 two-task local dataset executed by Harbor; metric.py loading reproduced; aggregation."""
import pytest

from _hc import pytestmark  # noqa: F401
from crucible.harborx import dataset as DS


@pytest.fixture(scope="module")
def ds(experiments):
    return experiments("dataset")


def test_dataset_runs_both_tasks(ds):
    assert ds["lint"] == {"depquota": "clean", "minishop": "clean"}
    seen = {(t["task"], t["agent"]): t["reward"] for t in ds["trials"]}
    assert seen == {("crucible/depquota-fixture", "oracle"): 1, ("crucible/minishop-fixture", "oracle"): 1,
                    ("crucible/depquota-fixture", "nop"): 0, ("crucible/minishop-fixture", "nop"): 0}


def test_metric_py_not_loaded_on_local_dataset_path(ds):
    assert ds["metric_py_sentinel_exists"] is False and ds["probe_metric_present"] is False


def test_crucible_aggregator(ds):
    cells = {(c["task"], c["agent"]): c for c in ds["aggregate"]["cells"]}
    assert all(c["valid"] == 1 and c["missing"] == 0 for c in cells.values())
    assert cells[("crucible/depquota-fixture", "oracle")]["pass_rate_over_valid"] == 1.0


def test_aggregator_keeps_failure_kinds_apart():
    """Pure: hand-written trial dicts (no Harbor result is fabricated as a Harbor run)."""
    mk = lambda o, e=None, cat="none", valid=True: {"task_name": "t", "agent": "a", "trial_name": o, "outcome": o,  # noqa: E731
                                                    "reward": 1 if o == "pass" else 0, "exception_type": e,
                                                    "error_category": cat, "reward_valid": valid}
    agg = DS.aggregate([mk("pass"), mk("fail", "AgentTimeoutError", "agent"),
                        mk("infra_error", "SandboxBuildFailedError", "infrastructure", False),
                        mk("invalid", "RewardFileNotFoundError", "verifier", False)],
                       expected=[("t", "a"), ("t", "b")])
    c = {(x["task"], x["agent"]): x for x in agg["cells"]}
    a = c[("t", "a")]
    assert (a["pass"], a["fail"], a["infra_error"], a["invalid"], a["timeouts"]) == (1, 1, 1, 1, 1)
    assert a["pass_rate_over_valid"] == 0.5                      # infra + invalid not in denominator
    assert c[("t", "b")]["missing"] == 1 and c[("t", "b")]["pass_rate_over_valid"] is None
