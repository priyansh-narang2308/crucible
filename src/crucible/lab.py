"""Live Lab: run a task's hidden feature tests against a chosen implementation.

The implementations are fixed and come from the factory (factory/click/<task>):
  base       pallets/click at the pinned commit, feature not implemented (what a nop agent leaves)
  reference  the task's reference solution
  <twin_id>  the reference with one recorded wrong twin applied (one requirement broken)

Nothing here accepts code or paths from the caller: the task and variant are checked
against the factory files, and every run happens in a fresh temporary copy of Click.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / "factory" / "click"
TASKS = ("M1", "M2", "M3", "M4", "M6")
RUN_TIMEOUT_S = 90
_SLOTS = asyncio.Semaphore(int(os.environ.get("CRUCIBLE_LAB_CONCURRENCY", "2")))


def click_base() -> Path | None:
    env = os.environ.get("CRUCIBLE_CLICK_BASE")
    candidates = [Path(env)] if env else []
    candidates += [ROOT.parent / "click", Path("/opt/click")]
    for c in candidates:
        if (c / "src" / "click" / "core.py").exists():
            return c
    return None


@lru_cache(maxsize=None)
def task_info(task: str) -> dict[str, Any]:
    if task not in TASKS:
        raise KeyError(task)
    d = FACTORY / task
    contract = yaml.safe_load((d / "contract.yaml").read_text())
    twins = json.loads((d / "twins.json").read_text())
    return {
        "task": task,
        "task_id": contract.get("task_id"),
        "title": contract.get("title"),
        "requirements": contract.get("requirements", {}),
        "reference_files": contract.get("reference_files", []),
        "test_file": contract.get("feature_test_file"),
        "twins": [{"id": t["twin_id"], "target": t["target"], "file": t["file"],
                   "rationale": t["rationale"], "old": t["old"], "new": t["new"]} for t in twins],
    }


def all_tasks() -> list[dict[str, Any]]:
    return [task_info(t) for t in TASKS]


def _prepare(task: str, variant: str, work: Path, base: Path) -> dict[str, Any]:
    info = task_info(task)
    shutil.copytree(base / "src", work / "src")
    (work / "tests").mkdir()
    # Click's own test helpers the feature tests may import
    for helper in ("conftest.py",):
        if (base / "tests" / helper).exists():
            shutil.copy(base / "tests" / helper, work / "tests" / helper)
    test_src = FACTORY / task / "tests" / Path(info["test_file"]).name
    shutil.copy(test_src, work / "tests" / test_src.name)
    diff: dict[str, Any] | None = None
    if variant != "base":
        for rel in info["reference_files"]:
            shutil.copy(FACTORY / task / "reference" / rel, work / rel)
    if variant not in ("base", "reference"):
        twin = next((t for t in info["twins"] if t["id"] == variant), None)
        if twin is None:
            raise KeyError(variant)
        target = work / twin["file"]
        src = target.read_text()
        if src.count(twin["old"]) != 1:
            raise RuntimeError("twin anchor does not match exactly once")
        target.write_text(src.replace(twin["old"], twin["new"]))
        diff = {"file": twin["file"], "old": twin["old"].rstrip("\n"), "new": twin["new"].rstrip("\n"),
                "target": twin["target"], "rationale": twin["rationale"]}
    return {"test_path": f"tests/{test_src.name}", "diff": diff}


def _run_sync(task: str, variant: str) -> dict[str, Any]:
    base = click_base()
    if base is None:
        return {"ok": False, "error": "Click checkout not found on this server."}
    info = task_info(task)
    with tempfile.TemporaryDirectory(prefix="crucible-lab-") as tmp:
        work = Path(tmp)
        prep = _prepare(task, variant, work, base)
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONPATH": "src",
               "PYTHONDONTWRITEBYTECODE": "1", "HOME": tmp}
        cmd = [sys.executable, "-m", "pytest", prep["test_path"], "-rA", "-q",
               "-p", "no:cacheprovider", "--no-header", "-o", "console_output_style=classic"]
        t0 = time.monotonic()
        try:
            proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True,
                                  timeout=RUN_TIMEOUT_S)
            out = proc.stdout + proc.stderr
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"Test run exceeded {RUN_TIMEOUT_S}s."}
        seconds = time.monotonic() - t0
    out = out.replace(tmp, "<work>")
    results: dict[str, str] = {}
    for line in out.splitlines():
        # -rA summary lines look like "PASSED tests/x.py::test_name"
        m = re.match(r"^(PASSED|FAILED|ERROR)\s+(\S+?)::(test_\w+)", line)
        if m:
            results[m.group(3)] = m.group(1)
    by_req: dict[str, dict[str, int]] = {r: {"passed": 0, "failed": 0} for r in info["requirements"]}
    for name, outcome in results.items():
        m = re.match(r"test_(r\d+)_", name)
        req = m.group(1).upper() if m else None
        if req in by_req:
            by_req[req]["passed" if outcome == "PASSED" else "failed"] += 1
    passed = sum(1 for v in results.values() if v == "PASSED")
    failed = len(results) - passed
    tail = "\n".join(out.strip().splitlines()[-60:])
    return {"ok": True, "task": task, "variant": variant, "passed": passed, "failed": failed,
            "total": len(results), "by_requirement": by_req, "diff": prep["diff"],
            "failed_tests": sorted(n for n, v in results.items() if v != "PASSED"),
            "seconds": round(seconds, 2), "returncode": proc.returncode, "output": tail,
            "command": "pytest " + prep["test_path"] + " -q"}


async def run(task: str, variant: str) -> dict[str, Any]:
    task_info(task)  # validates task
    if variant not in ("base", "reference") and variant not in {t["id"] for t in task_info(task)["twins"]}:
        raise KeyError(variant)
    async with _SLOTS:
        return await asyncio.to_thread(_run_sync, task, variant)


async def gauntlet(task: str) -> dict[str, Any]:
    """Run the reference, the base repository and every recorded twin for one task."""
    info = task_info(task)
    t0 = time.monotonic()
    ref = await run(task, "reference")
    base = await run(task, "base")
    rows = []
    for tw in info["twins"]:
        r = await run(task, tw["id"])
        if not r.get("ok"):
            return r
        target_failed = r["by_requirement"].get(tw["target"], {}).get("failed", 0)
        rows.append({"id": tw["id"], "target": tw["target"], "rationale": tw["rationale"],
                     "passed": r["passed"], "failed": r["failed"], "total": r["total"],
                     "caught": r["failed"] > 0, "attributed": target_failed > 0,
                     "failed_reqs": [k for k, v in r["by_requirement"].items() if v["failed"]]})
    return {"ok": ref.get("ok") and base.get("ok"), "task": task, "reference": ref, "base": base,
            "rows": rows, "caught": sum(r["caught"] for r in rows),
            "attributed": sum(r["attributed"] for r in rows), "seconds": round(time.monotonic() - t0, 1)}
