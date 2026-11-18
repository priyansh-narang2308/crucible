"""C8 Harbor result files are ingested faithfully (compared field by field with result.json)."""
import json
from pathlib import Path

from _hc import pytestmark, trial  # noqa: F401
from crucible.harborx import jobs as J


def test_ingest_matches_harbor_files(evidence):
    for k in ("oracle", "nop", "oracle_repeat", "nop_repeat"):
        job = evidence[k]
        jr = json.loads((Path(job["job_dir"]) / "result.json").read_text())
        assert job["job_id"] == jr["id"]
        t = trial(job)
        r = json.loads((Path(t["job_dir"]) / t["trial_name"] / "result.json").read_text())
        assert t["trial_id"] == r["id"] and t["task_checksum"] == r["task_checksum"]
        assert t["rewards"] == r["verifier_result"]["rewards"] and t["harbor_reward_valid"] == r["reward_valid"]
        assert t["agent"] == r["agent_info"]["name"] and t["model"] is None
        assert t["runtime_sec"] and t["runtime_sec"] > 0
        assert t["logs"]["trial_log"] and Path(t["logs"]["trial_log"]).exists()
        assert t["artifacts"] and all(a["sha256"] for a in t["artifacts"])


def test_missing_trial_result_is_not_success(tmp_path):
    (tmp_path / "job" / "trial_x").mkdir(parents=True)
    (tmp_path / "job" / "trial_x" / "config.json").write_text("{}")
    rec = J.ingest_job(tmp_path / "job")
    (t,) = rec.trials
    assert rec.missing_result and t["outcome"] == "missing" and not t["reward_valid"]
