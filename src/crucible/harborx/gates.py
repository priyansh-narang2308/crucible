"""Certification gates built from ingested Harbor evidence (Phase C8).

Each gate is PASS / WEAK / FAIL / NOT_RUN with reasons and evidence (job ids, trial ids,
paths). A gate whose Harbor step did not execute is NOT_RUN, never PASS."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

from crucible.policy import FAIL, NOT_RUN, PASS, WEAK, Gate

HARBOR_GATES = ("harbor_task_package", "harbor_lint", "harbor_environment_build", "harbor_oracle_success",
                "harbor_nop_rejection", "harbor_separate_verifier", "harbor_artifact_collection",
                "harbor_reward_validity", "harbor_reproducibility")
OPTIONAL_GATES = ("harbor_regrade_evidence",)


def _ev(t: dict | None) -> dict:
    if not t:
        return {}
    return {"job_id": t.get("job_id"), "job_dir": t.get("job_dir"), "trial_id": t.get("trial_id"),
            "trial_name": t.get("trial_name"), "reward": t.get("reward"), "outcome": t.get("outcome"),
            "exception": t.get("exception_type")}


def _only(job: dict | None) -> dict | None:
    if not job or not job.get("trials"):
        return None
    return job["trials"][0] if len(job["trials"]) == 1 else None


def task_package_gate(task: Path | None) -> Gate:
    if task is None or not Path(task).exists():
        return Gate("harbor_task_package", NOT_RUN, ["no task package was built"])
    task = Path(task)
    need = ["instruction.md", "task.toml", "environment/Dockerfile", "solution/solve.sh", "tests/test.sh",
            "tests/Dockerfile", "evidence/harbor_manifest.json"]
    missing = [n for n in need if not (task / n).exists()]
    why = [f"missing {m}" for m in missing]
    try:
        cfg = tomllib.loads((task / "task.toml").read_text())
    except Exception as e:  # noqa: BLE001
        return Gate("harbor_task_package", FAIL, why + [f"task.toml unparseable: {e}"])
    if cfg.get("verifier", {}).get("environment_mode") != "separate":
        why.append("verifier.environment_mode is not 'separate'")
    if not cfg.get("agent", {}).get("user") or cfg["agent"]["user"] == "root":
        why.append("agent runs as root")
    if "/crucible_out" not in cfg.get("artifacts", []):
        why.append("patch artifact /crucible_out not declared")
    if cfg.get("verifier", {}).get("environment", {}).get("network_mode") != "no-network":
        why.append("verifier environment is not no-network")
    return Gate("harbor_task_package", FAIL if why else PASS, why,
                {"task_dir": str(task), "task_name": cfg.get("task", {}).get("name")})


def lint_gate(lint: dict | None) -> Gate:
    if not lint:
        return Gate("harbor_lint", NOT_RUN, ["harbor lint was not run"])
    ev = {"json_path": lint.get("json_path"), "returncode": lint.get("returncode"), "selection": "ALL"}
    if lint["status"] == "clean":
        return Gate("harbor_lint", PASS, [], ev)
    if lint["status"] == "tool_error":
        return Gate("harbor_lint", NOT_RUN, ["harbor lint did not produce a usable JSON result"], ev)
    return Gate("harbor_lint", FAIL, [f"{f.get('rule')}: {f.get('message')}" for f in lint.get("findings", [])], ev)


def environment_build_gate(oracle_job: dict | None) -> Gate:
    t = _only(oracle_job)
    if t is None:
        return Gate("harbor_environment_build", NOT_RUN, ["no single oracle trial to show the environment built"])
    if t["error_category"] == "infrastructure":
        return Gate("harbor_environment_build", FAIL, [f"{t['exception_type']} during environment setup"], _ev(t))
    if not (t.get("timings") or {}).get("environment_setup"):
        return Gate("harbor_environment_build", NOT_RUN, ["trial records no environment setup"], _ev(t))
    return Gate("harbor_environment_build", PASS, [], _ev(t))


def oracle_gate(oracle_job: dict | None) -> Gate:
    t = _only(oracle_job)
    if t is None:
        return Gate("harbor_oracle_success", NOT_RUN, ["oracle job missing or not exactly one trial"])
    if t["outcome"] == "pass" and t["agent"] == "oracle":
        return Gate("harbor_oracle_success", PASS, [], _ev(t))
    if t["outcome"] in ("infra_error", "missing"):
        return Gate("harbor_oracle_success", NOT_RUN, [f"oracle trial {t['outcome']}: {t['invalid_reasons']}"], _ev(t))
    return Gate("harbor_oracle_success", FAIL,
                [f"oracle outcome {t['outcome']} reward {t['reward']}"] + t["invalid_reasons"], _ev(t))


def nop_gate(nop_job: dict | None) -> Gate:
    t = _only(nop_job)
    if t is None:
        return Gate("harbor_nop_rejection", NOT_RUN, ["nop job missing or not exactly one trial"])
    if t["outcome"] in ("infra_error", "missing"):
        return Gate("harbor_nop_rejection", NOT_RUN, [f"nop trial {t['outcome']}"], _ev(t))
    if not t["reward_valid"]:
        return Gate("harbor_nop_rejection", FAIL, ["nop reward invalid: the verifier cannot grade the base"]
                    + t["invalid_reasons"], _ev(t))
    if t["reward"] == 0 and t["agent"] == "nop":
        return Gate("harbor_nop_rejection", PASS, [], _ev(t))
    if t["reward"] >= 1:
        return Gate("harbor_nop_rejection", FAIL, ["unchanged base implementation earns full reward"], _ev(t))
    return Gate("harbor_nop_rejection", WEAK, [f"unchanged base earns partial reward {t['reward']}"], _ev(t))


def separate_verifier_gate(*jobs: dict | None) -> Gate:
    ts = [_only(j) for j in jobs]
    if not ts or any(t is None for t in ts):
        return Gate("harbor_separate_verifier", NOT_RUN, ["required trials missing"])
    bad = [t["trial_name"] for t in ts if t.get("verifier_mode") != "separate" or not t["timings"].get("verifier")]
    if bad:
        return Gate("harbor_separate_verifier", FAIL, [f"verifier did not run in separate mode: {bad}"])
    return Gate("harbor_separate_verifier", PASS, [], {"trials": [_ev(t) for t in ts]})


def patches_equivalent(a: str, b: str) -> bool:
    """Two git patches describe the same change: every line identical except `index` lines,
    whose blob ids must agree up to the shorter (abbreviated) id. Blob ids are content hashes,
    so this compares the exact pre- and post-image of every file."""
    la, lb = a.splitlines(), b.splitlines()
    if len(la) != len(lb):
        return False
    for x, y in zip(la, lb):
        if x.startswith("index ") and y.startswith("index "):
            (ra, *ma), (rb, *mb) = x[6:].split(" "), y[6:].split(" ")
            if ma != mb:
                return False
            for u, v in zip(ra.split(".."), rb.split("..")):
                n = min(len(u), len(v))
                if n < 7 or u[:n] != v[:n]:
                    return False
        elif x != y:
            return False
    return True


def _patch_files(t: dict) -> dict:
    return {a["path"]: a for a in t.get("artifacts", [])}


def artifact_gate(oracle_job: dict | None, expected_patch: str | None = None) -> Gate:
    t = _only(oracle_job)
    if t is None:
        return Gate("harbor_artifact_collection", NOT_RUN, ["no oracle trial"])
    why = []
    man = {m.get("source"): m for m in t.get("artifact_manifest", [])}
    if (man.get("/crucible_out") or {}).get("status") != "ok":
        why.append("/crucible_out not collected (artifact manifest status != ok)")
    files = _patch_files(t)
    p = files.get("artifacts/crucible_out/agent.patch")
    if not p:
        why.append("agent.patch not among collected artifacts")
    else:
        rec = Path(t["job_dir"]) / t["trial_name"] / "artifacts" / "crucible_out" / "agent.patch.sha256"
        if not rec.exists() or rec.read_text().split()[0] != p["sha256"]:
            why.append("agent.patch does not match the hash recorded by the export hook")
        exported = (Path(t["job_dir"]) / t["trial_name"] / p["path"]).read_text(errors="replace")
        if expected_patch is not None and not patches_equivalent(exported, expected_patch):
            why.append("exported agent.patch does not describe the same change as the solution patch")
    rw = t.get("rewards") or {}
    if rw.get("export_ok") != 1 or rw.get("patch_ok") != 1:
        why.append(f"verifier reports export_ok={rw.get('export_ok')} patch_ok={rw.get('patch_ok')}")
    return Gate("harbor_artifact_collection", FAIL if why else PASS, why,
                {**_ev(t), "patch_sha256": p["sha256"] if p else None})


def reward_validity_gate(*jobs: dict | None) -> Gate:
    ts = [t for j in jobs if j for t in j.get("trials", [])]
    if not ts:
        return Gate("harbor_reward_validity", NOT_RUN, ["no trials"])
    bad = [f"{t['trial_name']}: {t['invalid_reasons']}" for t in ts if not t["reward_valid"]]
    return Gate("harbor_reward_validity", FAIL if bad else PASS, bad, {"trials": [_ev(t) for t in ts]})


def reproducibility_gate(first: list[dict | None], second: list[dict | None]) -> Gate:
    """Same task checksum and identical reward dicts across two independent Harbor runs."""
    a, b = [_only(j) for j in first], [_only(j) for j in second]
    if not a or not b or any(t is None for t in a + b):
        return Gate("harbor_reproducibility", NOT_RUN, ["repeat runs missing"])
    why = []
    for x, y in zip(a, b):
        if x["task_checksum"] != y["task_checksum"]:
            why.append(f"{x['agent']}: task checksum changed between runs")
        if x["rewards"] != y["rewards"]:
            why.append(f"{x['agent']}: rewards differ {x['rewards']} vs {y['rewards']}")
    return Gate("harbor_reproducibility", FAIL if why else PASS, why,
                {"first": [_ev(t) for t in a], "second": [_ev(t) for t in b]})


def regrade_gate(source_job: dict | None, regraded: dict | None, *, expect_change: bool = True) -> Gate:
    if not source_job or not regraded:
        return Gate("harbor_regrade_evidence", NOT_RUN, ["no regrade performed"])
    t = _only(regraded)
    if t is None:
        return Gate("harbor_regrade_evidence", NOT_RUN, ["regrade produced no single trial"])
    rf = t.get("regraded_from") or {}
    why = []
    if t["agent_ran"]:
        why.append("agent execution recorded in the regraded trial")
    if rf.get("source_agent_dir_sha256") != rf.get("regraded_agent_dir_sha256"):
        why.append("agent outputs differ from the source trial")
    if regraded.get("source_unchanged") is False:
        why.append("source job directory changed during regrade")
    if not t["reward_valid"]:
        why.append(f"regraded reward invalid: {t['invalid_reasons']}")
    if expect_change and rf.get("source_reward") == t["reward"]:
        why.append("reward did not change although the verifier did")
    return Gate("harbor_regrade_evidence", FAIL if why else PASS, why,
                {**_ev(t), "source": rf})


def all_gates(e: dict) -> list[Gate]:
    """`e` is the harbor evidence dict written by `crucible harbor-certify`."""
    g = [task_package_gate(Path(e["task_dir"]) if e.get("task_dir") else None),
         lint_gate(e.get("lint")),
         environment_build_gate(e.get("oracle")),
         oracle_gate(e.get("oracle")),
         nop_gate(e.get("nop")),
         separate_verifier_gate(e.get("oracle"), e.get("nop")),
         artifact_gate(e.get("oracle"), Path(e["expected_patch_path"]).read_text() if e.get("expected_patch_path") else None),
         reward_validity_gate(e.get("oracle"), e.get("nop")),
         reproducibility_gate([e.get("oracle"), e.get("nop")], [e.get("oracle_repeat"), e.get("nop_repeat")])]
    if e.get("regrade"):
        g.append(regrade_gate(e.get("regrade_source"), e.get("regrade")))
    return g


def load_evidence(path: Path) -> dict:
    return json.loads(Path(path).read_text())
