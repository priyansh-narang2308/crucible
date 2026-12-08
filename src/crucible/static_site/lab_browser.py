"""Live Lab engine for the static site, run inside Pyodide (Python in WebAssembly).

It mirrors crucible.lab: build a fresh copy of pallets/click, apply the chosen
implementation (base, reference or one recorded wrong twin), and run the task's
hidden feature tests with pytest. Results are rendered with the same Jinja2
partials the server uses.
"""
import contextlib
import importlib
import io
import json
import os
import re
import sys
import time

import jinja2
import pytest

BUNDLE = json.loads(open("/crucible/bundle.json").read())
ENV = jinja2.Environment(loader=jinja2.DictLoader(BUNDLE["templates"]), autoescape=True)
_counter = [0]


def _write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


def _purge_modules():
    for name in list(sys.modules):
        if name == "click" or name.startswith("click.") or name == "conftest" or name.startswith("test_"):
            del sys.modules[name]
    importlib.invalidate_caches()


def task_info(task):
    return BUNDLE["tasks"][task]["info"]


def run(task, variant):
    t = BUNDLE["tasks"][task]
    info = t["info"]
    _counter[0] += 1
    work = f"/runs/{task}-{_counter[0]}"
    for rel, text in BUNDLE["click"].items():
        _write(work, rel, text)
    _write(work, "tests/conftest.py", BUNDLE["conftest"])
    _write(work, f"tests/{t['test_name']}", t["test_source"])
    diff = None
    if variant != "base":
        for rel, text in t["reference"].items():
            _write(work, rel, text)
    if variant not in ("base", "reference"):
        twin = next((x for x in info["twins"] if x["id"] == variant), None)
        if twin is None:
            raise KeyError(variant)
        path = os.path.join(work, twin["file"])
        src = open(path).read()
        if src.count(twin["old"]) != 1:
            raise RuntimeError("twin anchor does not match exactly once")
        with open(path, "w") as fh:
            fh.write(src.replace(twin["old"], twin["new"]))
        diff = {"file": twin["file"], "old": twin["old"].rstrip("\n"), "new": twin["new"].rstrip("\n"),
                "target": twin["target"], "rationale": twin["rationale"]}

    _purge_modules()
    old_cwd = os.getcwd()
    sys.path.insert(0, os.path.join(work, "src"))
    os.chdir(work)
    buf = io.StringIO()
    t0 = time.monotonic()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = pytest.main([f"tests/{t['test_name']}", "-rA", "-q", "-p", "no:cacheprovider",
                              "--no-header", "-o", "console_output_style=classic"])
    finally:
        os.chdir(old_cwd)
        sys.path.remove(os.path.join(work, "src"))
        _purge_modules()
    seconds = time.monotonic() - t0
    out = buf.getvalue().replace(work, "<work>")

    results = {}
    for line in out.splitlines():
        m = re.match(r"^(PASSED|FAILED|ERROR)\s+(\S+?)::(test_\w+)", line)
        if m:
            results[m.group(3)] = m.group(1)
    by_req = {r: {"passed": 0, "failed": 0} for r in info["requirements"]}
    for name, outcome in results.items():
        m = re.match(r"test_(r\d+)_", name)
        req = m.group(1).upper() if m else None
        if req in by_req:
            by_req[req]["passed" if outcome == "PASSED" else "failed"] += 1
    passed = sum(1 for v in results.values() if v == "PASSED")
    return {"ok": True, "task": task, "variant": variant, "passed": passed,
            "failed": len(results) - passed, "total": len(results), "by_requirement": by_req,
            "diff": diff, "failed_tests": sorted(n for n, v in results.items() if v != "PASSED"),
            "seconds": round(seconds, 2), "returncode": int(rc),
            "output": "\n".join(out.strip().splitlines()[-60:]),
            "command": f"pytest tests/{t['test_name']} -q"}


def run_html(task, variant):
    r = run(task, variant)
    return ENV.get_template("partials/lab_result.html").render(r=r, info=task_info(task))


def gauntlet_html(task, runs_json, seconds):
    runs = json.loads(runs_json)
    info = task_info(task)
    rows = []
    for tw in info["twins"]:
        r = runs[tw["id"]]
        target_failed = r["by_requirement"].get(tw["target"], {}).get("failed", 0)
        rows.append({"id": tw["id"], "target": tw["target"], "rationale": tw["rationale"],
                     "passed": r["passed"], "failed": r["failed"], "total": r["total"],
                     "caught": r["failed"] > 0, "attributed": target_failed > 0,
                     "failed_reqs": [k for k, v in r["by_requirement"].items() if v["failed"]]})
    g = {"ok": True, "task": task, "reference": runs["reference"], "base": runs["base"], "rows": rows,
         "caught": sum(x["caught"] for x in rows), "attributed": sum(x["attributed"] for x in rows),
         "seconds": round(seconds, 1)}
    return ENV.get_template("partials/lab_gauntlet.html").render(g=g, info=info)
