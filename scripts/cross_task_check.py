"""Cross-task distinctness check for the five click tasks.

Static: files and functions each reference patch touches, overlap of fail_to_pass
lists, and instruction similarity (Jaccard over word 5-grams).
Dynamic: every task's reference solution is graded by every OTHER task's verifier.
Distinct tasks must score 0.0 there: no solution may satisfy another task's tests.

Usage: python scripts/cross_task_check.py [--jobs 4]
Writes evidence/phase-f/click/cross_task.json.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from crucible.specfactory import Env  # noqa: E402

FEATURES = ["M1", "M4", "M2", "M3", "M6"]
RUNS = ROOT / "build/phase-f/click/runs"
TASKS = ROOT / "build/phase-f/click/tasks"


def patch_scope(patch: str) -> dict:
    files, funcs = [], set()
    for line in patch.splitlines():
        if line.startswith("+++ b/"):
            files.append(line[6:])
        m = re.match(r"@@ .* @@\s*(?:async\s+)?(?:def|class)\s+(\w+)", line)
        if m:
            funcs.add(m.group(1))
        m = re.match(r"\+\s*(?:def|class)\s+(\w+)", line)
        if m:
            funcs.add(m.group(1))
    return {"files": files, "functions": sorted(funcs)}


def shingles(text: str, n: int = 5) -> set:
    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()

    info = {}
    for f in FEATURES:
        s = json.loads((RUNS / f / "summary.json").read_text())
        tdir = TASKS / s["task_id"]
        info[f] = {
            "task_id": s["task_id"],
            "image": s["steps"]["census"]["image"],
            "tests": tdir / "tests",
            "patch": (tdir / "solution/solution.patch").read_text(),
            "f2p": set(json.loads((tdir / "tests/fail_to_pass.json").read_text())),
            "instruction": (tdir / "instruction.md").read_text(),
        }

    static = {f: patch_scope(info[f]["patch"]) for f in FEATURES}
    pairs = {}
    for x, y in itertools.combinations(FEATURES, 2):
        sx, sy = shingles(info[x]["instruction"]), shingles(info[y]["instruction"])
        pairs[f"{x}-{y}"] = {
            "shared_files": sorted(set(static[x]["files"]) & set(static[y]["files"])),
            "shared_functions": sorted(set(static[x]["functions"]) & set(static[y]["functions"])),
            "shared_fail_to_pass": len(info[x]["f2p"] & info[y]["f2p"]),
            "instruction_jaccard_5gram": round(len(sx & sy) / len(sx | sy), 3),
        }

    work = ROOT / "build/phase-f/click/cross"

    def cross(pair):
        sol, ver = pair
        r = Env(info[ver]["image"], info[ver]["tests"]).run(info[sol]["patch"], work / f"{sol}_on_{ver}")
        g = r.get("grading", {})
        f2p, p2p = g.get("fail_to_pass", {}), g.get("pass_to_pass", {})
        return sol, ver, {"status": r["status"], "reward": g.get("reward"),
                          "f2p_passed": f2p.get("passed"), "f2p_total": f2p.get("total"),
                          "p2p_broken": p2p.get("broken")}

    todo = [(s, v) for s in FEATURES for v in FEATURES if s != v]
    with ThreadPoolExecutor(a.jobs) as ex:
        results = list(ex.map(cross, todo))
    matrix = {f"{s} solution -> {v} verifier": r for s, v, r in results}
    ok = all(r["status"] == "ok" and r["reward"] == 0.0 for _, _, r in results)

    out = {
        "features": {f: {"task_id": info[f]["task_id"], **static[f], "fail_to_pass": len(info[f]["f2p"])}
                     for f in FEATURES},
        "pairs": pairs,
        "cross_solutions": matrix,
        "all_cross_rewards_zero": ok,
        "max_instruction_jaccard": max(p["instruction_jaccard_5gram"] for p in pairs.values()),
    }
    dst = ROOT / "evidence/phase-f/click/cross_task.json"
    dst.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("all_cross_rewards_zero", "max_instruction_jaccard")}))
    for k, r in matrix.items():
        print(f"  {k}: {r}")


if __name__ == "__main__":
    main()
