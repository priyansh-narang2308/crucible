"""Build ui/src/data/evidence.json from the committed evidence (no network, deterministic).

Every number the UI shows comes from this file, and every value here is read from
evidence/ or factory/ (never typed by hand). Each task entry carries the evidence
paths it was read from, so the UI can cite its sources.

Usage: python scripts/build_ui_data.py   (writes ui/src/data/evidence.json; or `npm run data` in ui/)
"""

from __future__ import annotations

import json
import subprocess
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "evidence/phase-f/click"
ORDER = ["M1", "M4", "M2", "M3", "M6"]  # approval order

# Explanations for results that are not clean passes, quoted from the reports that argue them.
NOTES = {
    "mu_018_or_to_and": {
        "text": "Only the reason text after \"Could not read response file '<name>': \" changes, and the "
                "instruction deliberately leaves that text unspecified, so this mutant is equivalent "
                "under the spec.",
        "source": "docs/PHASE_F3_FACTORY_M1.md",
    },
}


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT))


def task_entry(f: str, agents: dict) -> dict:
    sp = EV / f / "factory_summary.json"
    tp = EV / f / "task/task.toml"
    cp = ROOT / "factory/click" / f / "contract.yaml"
    s, toml, contract = json.loads(sp.read_text()), tomllib.loads(tp.read_text()), yaml.safe_load(cp.read_text())
    st = s["steps"]
    tw, mu = st["twins"], st["mutants"]
    agent = agents.get(f)
    twin_src = {t["twin_id"]: t for t in json.loads((ROOT / "factory/click" / f / "twins.json").read_text())}
    ip = EV / f / "task/instruction.md"
    f2p_path = EV / f / "task/tests/fail_to_pass.json"
    return {
        "feature": f,
        "task_id": s["task_id"],
        "title": toml["metadata"]["title"],
        "requirements": contract["requirements"],
        "fail_to_pass": st["split"]["fail_to_pass"],
        "guards": len(st["split"]["guards"]),
        "pass_to_pass": toml["metadata"]["pass_to_pass_count"],
        "per_requirement": st["split"]["per_requirement"],
        "local": {"base": st["verify"]["base_reward"], "reference": st["verify"]["reference_reward"]},
        "harbor": {a: {"reward": st[f"harbor_{a}"]["rewards"][0], "expected": st[f"harbor_{a}"]["expected"],
                       "pass": st[f"harbor_{a}"]["pass"], "seconds": st[f"harbor_{a}"]["seconds"]}
                   for a in ("nop", "oracle")},
        "twins": {"total": tw["n"], **tw["by_class"]},
        "mutants": {"generated": mu["generated"], "valid": mu["valid"], "killed": mu["killed"],
                    "score": mu["mutation_score"]},
        "approval": {"approver": s["approval"]["approver"], "quote": s["approval"]["quote"]},
        "model_calls": s["model_calls"],
        "agent": None if agent is None else {
            "model": agent["model"], "reward": agent["reward"], "f2p": agent["f2p"],
            "p2p_broken": agent["p2p_broken"], "steps": agent["agent_steps"]},
        "detail": {
            "instruction": ip.read_text(),
            "fail_to_pass_tests": json.loads(f2p_path.read_text()),
            "guard_tests": st["split"]["guards"],
            "twins": [{**t, "file": twin_src[t["twin_id"]]["file"], "old": twin_src[t["twin_id"]]["old"],
                       "new": twin_src[t["twin_id"]]["new"]} for t in tw["items"]],
            "mutants": [{**m, "note": NOTES.get(m["mutant_id"])} for m in mu["items"]],
            "census": st["census"],
            "harbor_command": {a: st[f"harbor_{a}"]["command"] for a in ("nop", "oracle")},
            "agent_run": None if agent is None else {
                k: agent[k] for k in ("seconds", "agent_seconds", "agent_stop", "tokens_in", "tokens_out",
                                      "trial_dir")},
        },
        "sources": [rel(sp), rel(tp), rel(cp), rel(ip), rel(f2p_path),
                    rel(ROOT / "factory/click" / f / "twins.json")],
    }


def cross_entry(cross: dict) -> dict:
    """Every task's reference solution graded by every other task's verifier, plus overlap facts."""
    runs = []
    for key, r in cross["cross_solutions"].items():
        sol, ver = key.replace(" verifier", "").split(" solution -> ")
        runs.append({"solution": sol, "verifier": ver, **r})
    pairs = [{"a": k.split("-")[0], "b": k.split("-")[1], **v} for k, v in cross["pairs"].items()]
    return {"features": cross["features"], "runs": runs, "pairs": pairs,
            "all_zero": cross["all_cross_rewards_zero"],
            "max_instruction_jaccard": cross["max_instruction_jaccard"]}


def agent_entry(r: dict) -> dict:
    """One local-agent Harbor trial, with its full (already redacted) trajectory."""
    d = ROOT / r["trial_dir"]
    traj = json.loads((d / "trajectory.json").read_text())
    return {**{k: r[k] for k in ("model", "feature", "task_id", "reward", "f2p", "p2p_broken", "agent_steps",
                                 "agent_stop", "agent_seconds", "seconds", "tokens_in", "tokens_out",
                                 "trial_dir", "exception")},
            "visibility": traj["tests_and_solution_visibility"],
            "steps": traj["steps"],
            "sources": [rel(d / "trajectory.json"), rel(d / "grading.json"), rel(d / "trial_result.json")]}


def main() -> None:
    agents_path = EV / "agents/results.json"
    agents_list = json.loads(agents_path.read_text())
    agents = {r["feature"]: r for r in agents_list}
    tasks = [task_entry(f, agents) for f in ORDER]
    cross_path = EV / "cross_task.json"
    cross = json.loads(cross_path.read_text())
    first = tomllib.loads((EV / "M1/task/task.toml").read_text())["metadata"]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()

    def total(key: str, sub: str) -> int:
        return sum(t[key][sub] for t in tasks)

    data = {
        "generated_from_commit": commit,
        "repo": {"name": first["repo"], "ref": first["base_ref"], "commit": first["base_commit"],
                 "license": first["license"]},
        "harbor_version": "0.25.0",
        "totals": {
            "tasks": len(tasks),
            "fail_to_pass": sum(t["fail_to_pass"] for t in tasks),
            "pass_to_pass": tasks[0]["pass_to_pass"] - tasks[0]["guards"],
            "mutants_killed": total("mutants", "killed"),
            "mutants_valid": total("mutants", "valid"),
            "twins": total("twins", "total"),
            "twins_attributed": total("twins", "attributed"),
            "twins_survived": total("twins", "survived"),
            "twins_misattributed": total("twins", "misattributed"),
            "harbor_checks": sum(2 for _ in tasks),
            "harbor_checks_passed": sum(t["harbor"][a]["pass"] for t in tasks for a in ("nop", "oracle")),
            "cross_runs": len(cross["cross_solutions"]),
            "cross_runs_zero": sum(1 for r in cross["cross_solutions"].values() if r["reward"] == 0.0),
            "max_instruction_jaccard": cross["max_instruction_jaccard"],
            "model_calls": sum(t["model_calls"] for t in tasks),
            "spend_usd": 0,
        },
        "tasks": tasks,
        "cross": cross_entry(cross),
        "agent_runs": [agent_entry(r) for f in ORDER for r in agents_list if r["feature"] == f],
        "sources": [rel(cross_path), rel(agents_path)],
    }
    out = ROOT / "ui/src/data/evidence.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"_generated_by": "scripts/build_ui_data.py (do not edit)", **data},
                              indent=1, sort_keys=True) + "\n")
    print(f"wrote {rel(out)}: {json.dumps(data['totals'])}")


if __name__ == "__main__":
    main()
