"""C1 Harbor task packaging (real files, schema checked by the real Harbor models)."""
import json
import tomllib

from _hc import pytestmark  # noqa: F401


def test_layout_and_manifest(built):
    t, m = built["task"], built["manifest"]
    for rel in ("instruction.md", "task.toml", "environment/Dockerfile", "solution/solve.sh", "tests/test.sh",
                "evidence/harbor_manifest.json"):
        assert (t / rel).exists(), rel
    for k in ("task_id", "starting_repository", "contract_sha256", "environment", "harbor_version",
              "crucible_version", "certification_run_id"):
        assert m[k], k
    assert m["harbor_version"] == "0.26.0" and m["label"].startswith("SYNTHETIC")
    assert m["starting_repository"]["commit"] and m["starting_repository"]["tree_sha256"]
    assert json.loads((t / "evidence" / "harbor_manifest.json").read_text())["contract_sha256"] == m["contract_sha256"]


def test_task_toml_validates_against_harbor_model(built):
    from harbor.models.task.config import TaskConfig
    raw = tomllib.loads((built["task"] / "task.toml").read_text())
    cfg = TaskConfig.model_validate(raw)                      # Harbor's own schema
    assert cfg.verifier.environment_mode.value == "separate"
    assert cfg.agent.user == "agent"
    assert set(raw) <= {"schema_version", "artifacts", "task", "metadata", "environment", "agent", "verifier"}


def test_hidden_suite_not_in_agent_context(built):
    env = built["task"] / "environment"
    names = {p.name for p in env.rglob("*")}
    assert not names & {"expected.json", "scenarios.json", "judge.py", "contract.yaml"}
