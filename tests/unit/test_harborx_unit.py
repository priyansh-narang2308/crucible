"""Pure unit tests for crucible.harborx. The result dicts here are HAND-WRITTEN inputs for the
parser; they are not Harbor runs and are never reported as integration evidence."""
import json

import pytest

from crucible.harborx import cli, jobs as J
from crucible.harborx.gates import patches_equivalent


def test_shell_strings_refused(tmp_path):
    with pytest.raises(TypeError):
        cli.run("run -p x", log_dir=tmp_path, name="x")


def test_billable_agents_and_models_need_approval():
    with pytest.raises(cli.HarborError, match="live approval"):
        J.RunSpec(path="t", agent="claude-code").argv()
    with pytest.raises(cli.HarborError, match="model"):
        J.RunSpec(path="t", agent="oracle", model="anthropic/x").argv()
    a = J.RunSpec(path="t", agent="claude-code", model="anthropic/x", live_approved=True).argv()
    assert a[a.index("-m") + 1] == "anthropic/x"


def test_argv_is_a_list_with_each_value_separate():
    a = J.RunSpec(path="t; rm -rf x", agent="oracle", agent_env={"A": "b c"}, n_concurrent=2).argv()
    assert any(x.endswith("/t; rm -rf x") for x in a)            # passed as ONE argument, never to a shell
    assert a[a.index("--ae") + 1] == "A=b c" and a[a.index("-n") + 1] == "2"


def test_credentials_scrubbed(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "y")
    env, removed = cli.scrubbed_env()
    assert not {"ANTHROPIC_API_KEY", "OPENAI_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"} & set(env)
    assert env["HARBOR_TELEMETRY"] == "off" and "ANTHROPIC_API_KEY" in removed
    assert cli._redact(["--ae", "ANTHROPIC_API_KEY=sk-1"])[1] == "ANTHROPIC_API_KEY=<redacted>"


@pytest.mark.parametrize("exc,cat", [("SandboxBuildFailedError", "infrastructure"), ("AgentTimeoutError", "agent"),
                                     ("VerifierTimeoutError", "verifier"), ("ApiRateLimitError", "model_api"),
                                     ("WeirdError", "unknown"), (None, "none")])
def test_error_categories(exc, cat):
    assert J.error_category(exc) == cat


def _trial(tmp_path, result: dict):
    t = tmp_path / "job" / "trial"
    t.mkdir(parents=True)
    (t / "result.json").write_text(json.dumps(result))
    return J.ingest_trial(t)


@pytest.mark.parametrize("rewards,exc,outcome", [
    ({"reward": 1}, None, "pass"), ({"reward": 0}, None, "fail"), ({"reward": 1.5}, None, "invalid"),
    ({"reward": float("nan")}, None, "invalid"), ({"score": 1}, None, "invalid"), (None, None, "invalid"),
    ({"reward": 1}, "UnheardOfError", "invalid"), (None, "SandboxBuildFailedError", "infra_error"),
    ({"reward": 0}, "AgentTimeoutError", "fail")])
def test_outcomes(tmp_path, rewards, exc, outcome):
    r = {"id": "x", "trial_name": "trial", "verifier_result": {"rewards": rewards} if rewards is not None else None,
         "exception_info": {"exception_type": exc} if exc else None,
         "reward_valid": rewards is not None and exc not in ("SandboxBuildFailedError",)}
    assert _trial(tmp_path, r).outcome == outcome


def test_patch_equivalence_abbreviated_index():
    a = "diff --git a/f b/f\nindex 1234567..89abcde 100644\n--- a/f\n+++ b/f\n@@ -1 +1 @@\n-x\n+y\n"
    b = a.replace("1234567..89abcde", "1234567aaaa..89abcdeffff")
    assert patches_equivalent(a, b)
    assert not patches_equivalent(a, b.replace("89abcdeffff", "89abcdf0000"))
    assert not patches_equivalent(a, a.replace("+y", "+z"))
