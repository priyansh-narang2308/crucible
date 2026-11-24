"""Run local Ollama agents on the five click tasks through Harbor 0.25 ($0).

Usage: python scripts/run_agents.py --models gemma4:e2b qwen3.5:2b [--features M2 M3]

For each (model, task): the organisers' command with a custom agent import path,
    harbor run -p <task> -a crucible.agents.ollama_bash:OllamaBashAgent -m <model> -k 1 -o <out> --no-delete -y
then the reward, the verifier's F2P/P2P breakdown and the agent's trajectory stats are
recorded in build/phase-f/click/agents/results.json (one entry per run, appended).
Runs are sequential: one model in memory at a time on a 16 GB machine.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARBOR = ROOT / ".venv-harbor025/bin/harbor"
TASKS = ROOT / "build/phase-f/click/tasks"
OUT = ROOT / "build/phase-f/click/agents"
FEATURES = {"M1": "click-response-files", "M4": "click-option-conflicts", "M2": "click-duration-type",
            "M3": "click-choice-prefix", "M6": "click-sensitive-options"}
AGENT = "crucible.agents.ollama_bash:OllamaBashAgent"


def ensure_docker() -> None:
    # Docker Desktop has stopped on its own during long sessions; restart it if needed.
    if subprocess.run(["docker", "info"], capture_output=True).returncode == 0:
        return
    subprocess.run(["open", "-a", "Docker"])
    for _ in range(80):
        time.sleep(3)
        if subprocess.run(["docker", "info"], capture_output=True).returncode == 0:
            return
    raise SystemExit("docker did not start")


def one(model: str, feature: str) -> dict:
    ensure_docker()
    slug = model.replace(":", "_").replace("/", "_")
    out = OUT / slug / feature
    if out.exists():
        subprocess.run(["rm", "-rf", str(out)], check=True)
    out.mkdir(parents=True)
    cmd = [str(HARBOR), "run", "-p", str(TASKS / FEATURES[feature]), "-a", AGENT, "-m", model,
           "-k", "1", "-o", str(out), "--no-delete", "-y"]
    t0 = time.time()
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, timeout=3600)
    (out / "harbor.stdout.log").write_text(p.stdout + p.stderr)
    trials = [d for d in out.glob("*/*") if d.is_dir() and (d / "result.json").exists()]
    rec = {"model": model, "feature": feature, "task_id": FEATURES[feature], "harbor_exit": p.returncode,
           "seconds": round(time.time() - t0, 1), "trials": len(trials)}
    if len(trials) == 1:
        t = trials[0]
        res = json.loads((t / "result.json").read_text())
        rec["reward"] = (res.get("verifier_result") or {}).get("rewards", {}).get("reward")
        rec["exception"] = (res.get("exception_info") or {}).get("exception_type")
        g = t / "verifier/grading.json"
        if g.exists():
            gr = json.loads(g.read_text())
            rec["f2p"] = f'{gr["fail_to_pass"]["passed"]}/{gr["fail_to_pass"]["total"]}'
            rec["p2p_broken"] = gr["pass_to_pass"]["broken"]
        tj = t / "agent/trajectory.json"
        if tj.exists():
            j = json.loads(tj.read_text())
            rec.update(agent_steps=len(j["steps"]), agent_stop=j["stop"], agent_seconds=j["seconds"])
        ar = res.get("agent_result") or {}
        rec["tokens_in"], rec["tokens_out"] = ar.get("n_input_tokens"), ar.get("n_output_tokens")
        rec["trial_dir"] = str(t.relative_to(ROOT))
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--features", nargs="+", default=list(FEATURES))
    a = ap.parse_args()
    results_file = OUT / "results.json"
    results = json.loads(results_file.read_text()) if results_file.exists() else []
    for model in a.models:
        for f in a.features:
            rec = one(model, f)
            results = [r for r in results if not (r["model"] == model and r["feature"] == f)] + [rec]
            results_file.write_text(json.dumps(results, indent=1) + "\n")
            print(json.dumps(rec), flush=True)


if __name__ == "__main__":
    main()
