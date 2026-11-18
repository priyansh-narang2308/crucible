"""C13 resource limits and timeouts under real Harbor trials."""
import pytest

from _hc import pytestmark  # noqa: F401


@pytest.fixture(scope="module")
def res(experiments):
    return experiments("resources")


@pytest.fixture(scope="module")
def tos(experiments):
    return experiments("timeouts")


def test_memory_cap_enforced(res):
    r = res["memory-cap-256mb-alloc-700mb"]
    assert r["agent_hog_txt"].strip() == "hog exit 137"        # OOM-killed inside the 256 MB cap


def test_cpu_limit_policy_without_verifier_value_is_invalid(res):
    r = res["cpu-limit-policy-without-verifier-cpus"]
    assert r["exception_type"] == "ValueError" and r["reward_valid"] is False and r["outcome"] == "invalid"


def test_overrides_and_rebuild_still_pass(res):
    for k in ("override-cpus-0.5-mem-512", "force-build", "cached-build"):
        assert res[k]["outcome"] == "pass", k


def test_agent_timeout_is_graded_agent_failure(tos):
    r = tos["agent-timeout-15s"]
    assert r["exception_type"] == "AgentTimeoutError" and r["error_category"] == "agent"
    assert r["reward_valid"] and r["outcome"] == "fail"


def test_verifier_timeout_is_invalid_not_failure(tos):
    r = tos["verifier-timeout-15s"]
    assert r["exception_type"] == "VerifierTimeoutError" and r["outcome"] == "invalid" and not r["reward_valid"]


def test_two_concurrent_jobs_are_isolated(res):
    c = res["concurrent-2-jobs"]
    assert c["oracle"]["outcome"] == "pass" and c["oracle"]["reward"] == 1
    assert c["nop"]["outcome"] == "fail" and c["nop"]["reward"] == 0
