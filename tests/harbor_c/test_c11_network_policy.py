"""C11 network policy behaviour recorded from real Harbor trials (agent and verifier probes)."""
import pytest

from _hc import pytestmark  # noqa: F401


@pytest.fixture(scope="module")
def net(experiments):
    return experiments("network")


def test_default_agent_allowlist_blocks_http(net):
    p = net["agent-allowlist-empty(default)"]["agent_netprobe"]
    assert p["https_example"].startswith("blocked") and p["http_ip"].startswith("blocked")


def test_no_network_blocks_http(net):
    p = net["agent-no-network"]["agent_netprobe"]
    assert p["https_example"].startswith("blocked") and p["http_ip"].startswith("blocked")


def test_public_opens_http(net):
    assert net["agent-public"]["agent_netprobe"]["https_example"].startswith("open")


@pytest.mark.parametrize("case", ["agent-allowlist-example.com", "agent-cli-allow-agent-host"])
def test_allowlist_opens_only_listed_host(net, case):
    p = net[case]["agent_netprobe"]
    assert p["https_example"].startswith("open") and p["http_ip"].startswith("blocked")


def test_verifier_offline_in_every_case(net):
    for k, v in net.items():
        if k.startswith("_"):
            continue
        assert v["verifier_network"]["https_example"].startswith("blocked"), k
        assert v["reward"] == 1, k


def test_dns_residual_recorded_not_claimed_closed(net):
    """RESIDUAL R-B (documented): names resolve in every mode, including no-network, for both the
    agent and the verifier. This test records the observation; it is not a security pass."""
    assert {v["agent_netprobe"]["dns"] for k, v in net.items() if not k.startswith("_")} == {"resolves"}


def test_icmp_observation_recorded_per_mode(net):
    """R-B2: ICMP from the agent uid is OBSERVED and recorded per mode (no claim either way)."""
    for k, v in net.items():
        if not k.startswith("_"):
            assert v["agent_icmp"] and v["agent_icmp"].startswith("icmp:")
