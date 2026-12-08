"""Build the static Crucible Workbench (all tabs + in-browser Live Lab).

Usage: uv run python scripts/build_static.py OUT_DIR [--click PATH_TO_CLICK_CHECKOUT]

The output is plain files (HTML, JSON, JS) that any static host can serve. The Live Lab
runs pytest on pallets/click in the visitor's browser through Pyodide.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from crucible import lab
from crucible.server import NAV_ITEMS, TEMPLATES_DIR, load_evidence, page_context

ROOT = Path(__file__).resolve().parents[1]
STATIC_SRC = ROOT / "src" / "crucible" / "static_site"
CLICK_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def bundle(click: Path) -> dict:
    head = subprocess.run(["git", "-C", str(click), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head and head != CLICK_COMMIT:
        raise SystemExit(f"{click} is at {head}, expected {CLICK_COMMIT}")
    files = {f"src/click/{p.name}": p.read_text() for p in sorted((click / "src" / "click").glob("*.py"))}
    tasks = {}
    for t in lab.TASKS:
        info = lab.task_info(t)
        d = lab.FACTORY / t
        test = d / "tests" / Path(info["test_file"]).name
        tasks[t] = {"info": info, "test_name": test.name, "test_source": test.read_text(),
                    "reference": {rel: (d / "reference" / rel).read_text() for rel in info["reference_files"]}}
    templates = {f"partials/{p.name}": p.read_text() for p in (TEMPLATES_DIR / "partials").glob("*.html")}
    return {"commit": CLICK_COMMIT, "click": files, "conftest": (click / "tests" / "conftest.py").read_text(),
            "tasks": tasks, "templates": templates}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--click", default=None)
    a = ap.parse_args()
    click = Path(a.click) if a.click else lab.click_base()
    if click is None:
        raise SystemExit("pass --click PATH (a pallets/click checkout at the pinned commit)")
    out = Path(a.out)
    if out.exists():
        shutil.rmtree(out)
    (out / "lab").mkdir(parents=True)

    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=select_autoescape(["html"]))
    data = load_evidence()
    tasks_by_feature = {t["feature"]: t for t in data.get("tasks", [])}
    first = data["tasks"][0]["feature"] if data.get("tasks") else "M3"

    def page(name: str, tab: str, **extra) -> None:
        ctx = {**page_context(data, tab, static_site=True), **extra}
        (out / name).write_text(env.get_template("base.html").render(**ctx))

    def lab_ctx(task: str) -> dict:
        return {"lab_tasks": lab.all_tasks(), "lab_task": lab.task_info(task), "lab_ready": True}

    for item in NAV_ITEMS:
        tab = item["id"]
        name = "index.html" if tab == "overview" else f"tab-{tab}.html"
        if tab == "lab":
            page(name, tab, **lab_ctx("M3"))
        elif tab == "inspector":
            page(name, tab, selected_task=tasks_by_feature.get(first, {}), selected_feature=first)
        else:
            page(name, tab)
    for t in lab.TASKS:
        page(f"lab-{t}.html", "lab", **lab_ctx(t))
    for f, task in tasks_by_feature.items():
        page(f"inspector-{f}.html", "inspector", selected_task=task, selected_feature=f)

    (out / "evidence.json").write_text(json.dumps(data, indent=1))
    cert = ROOT / "evidence" / "phase-b" / "certificates" / "fixture_certify_docker.json"
    if cert.exists():
        shutil.copy(cert, out / "certificate.json")
    (out / "lab" / "bundle.json").write_text(json.dumps(bundle(click)))
    shutil.copy(STATIC_SRC / "lab_browser.py", out / "lab" / "lab_browser.py")
    shutil.copy(STATIC_SRC / "lab-engine.js", out / "lab-engine.js")
    print(f"wrote {sum(1 for _ in out.rglob('*') if _.is_file())} files to {out}")


if __name__ == "__main__":
    main()
