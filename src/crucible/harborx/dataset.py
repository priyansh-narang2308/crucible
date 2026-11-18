"""Local Harbor datasets and the Crucible-side aggregator.

Harbor 0.26.0 treats a local `-p DIR` whose children are task directories as a dataset
(harbor/models/job/config.py `_get_local_task_configs`). A dataset-level `metric.py` is loaded
only for *package* datasets (harbor/job.py, job_plan.py `resolve_dataset_metrics`); on the
local path only job-config metrics (default Mean) apply. This is reproduced empirically in
tests/harbor_c/test_dataset.py rather than assumed. Crucible therefore aggregates from the
original trial results itself, transparently."""
from __future__ import annotations

import json
import shutil
from collections import defaultdict
from pathlib import Path

METRIC_PY = '''# /// script
# dependencies = []
# ///
"""Probe metric: if Harbor ever loads this file on the local-dataset path it writes a sentinel
next to itself and reports a distinctive key. Used to TEST whether metric.py is loaded."""
import json
import pathlib
import sys

pathlib.Path(__file__).with_name("METRIC_PY_WAS_LOADED").write_text("yes")
print(json.dumps({"crucible_probe_metric": 42}))
'''


def assemble(tasks: list[Path], out: Path, *, with_metric_probe: bool = True) -> Path:
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for t in tasks:
        shutil.copytree(t, out / Path(t).name, symlinks=True)
    if with_metric_probe:
        (out / "metric.py").write_text(METRIC_PY)
    return out


def aggregate(trials: list[dict], expected: list[tuple[str, str]] | None = None) -> dict:
    """Per (task, agent): counts by outcome. pass_rate is over VALID trials only; infrastructure
    errors and invalid rewards are reported, never counted as agent failures. `expected` lists
    (task_name, agent) pairs that should have a trial; absent ones are reported as missing."""
    cells: dict = defaultdict(lambda: {"pass": 0, "fail": 0, "invalid": 0, "infra_error": 0, "missing": 0,
                                       "agent_error_with_valid_reward": 0, "timeouts": 0, "regraded": 0,
                                       "trials": []})
    for t in trials:
        c = cells[(t.get("task_name"), t.get("agent"))]
        c[t["outcome"]] += 1
        if t.get("error_category") == "agent" and t.get("reward_valid"):
            c["agent_error_with_valid_reward"] += 1
        if (t.get("exception_type") or "").endswith("TimeoutError"):
            c["timeouts"] += 1
        if t.get("regraded_from"):
            c["regraded"] += 1
        c["trials"].append({"trial": t["trial_name"], "outcome": t["outcome"], "reward": t.get("reward"),
                            "exception": t.get("exception_type")})
    for task, agent in expected or []:
        if (task, agent) not in cells:
            cells[(task, agent)]["missing"] += 1
    out = []
    for (task, agent), c in sorted(cells.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        valid = c["pass"] + c["fail"]
        out.append({"task": task, "agent": agent, **c, "valid": valid,
                    "pass_rate_over_valid": round(c["pass"] / valid, 6) if valid else None,
                    "rule": "pass_rate = pass / (pass + fail); invalid, infra_error and missing are excluded "
                            "from the denominator and reported separately"})
    return {"cells": out, "n_trials": len(trials)}
