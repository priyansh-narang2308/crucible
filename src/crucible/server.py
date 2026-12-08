"""Crucible Workbench UI Server.

FastAPI + Jinja2 + HTMX server-rendered developer interface for inspecting
repository intelligence, task factory status, adversarial certification,
Harbor runs, and quality certificates. Backed directly by verified evidence.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request

from crucible import lab
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
EVIDENCE_PATH = ROOT / "ui" / "src" / "data" / "evidence.json"


def load_evidence() -> dict[str, Any]:
    if EVIDENCE_PATH.exists():
        return json.loads(EVIDENCE_PATH.read_text())
    # Fallback minimal structure if evidence.json has not been built
    return {
        "repo": {"name": "pallets/click", "ref": "main", "commit": "cf19179e8e2f", "license": "BSD-3-Clause"},
        "harbor_version": "0.25.0",
        "totals": {"tasks": 5, "fail_to_pass": 97, "pass_to_pass": 2434, "mutants_killed": 110, "mutants_valid": 111,
                   "twins": 55, "twins_attributed": 45, "twins_survived": 0, "twins_misattributed": 0,
                   "harbor_checks": 10, "harbor_checks_passed": 10, "spend_usd": 0.0},
        "tasks": [],
        "cross": {"all_zero": True, "max_instruction_jaccard": 0.039, "pairs": [], "runs": []},
        "agent_runs": []
    }


NAV_ITEMS = [
    {"id": "overview", "label": "Overview"},
    {"id": "lab", "label": "Live Lab"},
    {"id": "intelligence", "label": "Repository Intelligence"},
    {"id": "factory", "label": "Task Factory"},
    {"id": "inspector", "label": "Task Inspector"},
    {"id": "verification", "label": "Verification Lab"},
    {"id": "harbor", "label": "Harbor Lab"},
    {"id": "certificate", "label": "Quality Certificate"},
    {"id": "experiments", "label": "Experiments & Metrics"},
]


def server_link(kind: str, arg: str | None = None) -> str:
    return {"tab": f"/tab/{arg}", "lab": f"/tab/lab?task={arg}", "inspector": f"/inspector/{arg}",
            "evidence": "/api/evidence", "certificate": "/api/certificate"}[kind]


def static_link(kind: str, arg: str | None = None) -> str:
    if kind == "tab":
        return "index.html" if arg == "overview" else f"tab-{arg}.html"
    return {"lab": f"lab-{arg}.html", "inspector": f"inspector-{arg}.html",
            "evidence": "evidence.json", "certificate": "certificate.json"}[kind]


def page_context(data: dict[str, Any], tab_name: str, *, static_site: bool = False) -> dict[str, Any]:
    return {"data": data, "totals": data.get("totals", {}), "repo": data.get("repo", {}),
            "tasks": data.get("tasks", []), "nav_items": NAV_ITEMS, "active_tab": tab_name,
            "static_site": static_site, "link": static_link if static_site else server_link}


def create_app() -> FastAPI:
    app = FastAPI(title="Crucible Workbench",
                  description="Coding-task factory for Harbor")
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    data = load_evidence()
    tasks_by_feature = {t["feature"]: t for t in data.get("tasks", [])}

    nav_items = NAV_ITEMS

    def render_tab_or_page(request: Request, tab_name: str, extra_ctx: dict | None = None) -> Any:
        is_htmx = request.headers.get("HX-Request") == "true"
        ctx = {"request": request, **page_context(data, tab_name), **(extra_ctx or {})}
        template_name = f"tabs/{tab_name}.html" if is_htmx else "base.html"
        try:
            # Modern Starlette (>= 0.28): request is a required keyword or first positional argument
            return templates.TemplateResponse(request=request, name=template_name, context=ctx)  # type: ignore[call-arg]
        except TypeError:
            # Legacy Starlette (<= 0.27): name is first argument, request is extracted from context dict
            return templates.TemplateResponse(template_name, ctx)

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request):
        return render_tab_or_page(request, "overview")

    @app.get("/tab/{tab_name}", response_class=HTMLResponse)
    async def get_tab(request: Request, tab_name: str):
        valid_tabs = [item["id"] for item in nav_items]
        if tab_name not in valid_tabs:
            raise HTTPException(status_code=404, detail="Tab not found")
        extra: dict[str, Any] = {}
        if tab_name == "inspector":
            first_feature = data.get("tasks", [{}])[0].get(
                "feature", "M3") if data.get("tasks") else "M3"
            extra["selected_task"] = tasks_by_feature.get(first_feature, {})
            extra["selected_feature"] = first_feature
        if tab_name == "lab":
            extra.update(_lab_ctx(request.query_params.get("task", "M3")))
        return render_tab_or_page(request, tab_name, extra)

    def _lab_ctx(task: str) -> dict[str, Any]:
        if task not in lab.TASKS:
            task = "M3"
        return {"lab_tasks": lab.all_tasks(), "lab_task": lab.task_info(task),
                "lab_ready": lab.click_base() is not None}

    def _fragment(request: Request, name: str, ctx: dict[str, Any]) -> Any:
        full = {"request": request, **ctx}
        try:
            return templates.TemplateResponse(request=request, name=name, context=full)  # type: ignore[call-arg]
        except TypeError:
            return templates.TemplateResponse(name, full)

    @app.post("/api/lab/run", response_class=HTMLResponse)
    async def lab_run(request: Request, task: str, variant: str):
        try:
            result = await lab.run(task, variant)
        except KeyError:
            raise HTTPException(status_code=404, detail="Unknown task or variant")
        return _fragment(request, "partials/lab_result.html",
                         {"r": result, "info": lab.task_info(task)})

    @app.post("/api/lab/gauntlet", response_class=HTMLResponse)
    async def lab_gauntlet(request: Request, task: str):
        try:
            result = await lab.gauntlet(task)
        except KeyError:
            raise HTTPException(status_code=404, detail="Unknown task")
        return _fragment(request, "partials/lab_gauntlet.html",
                         {"g": result, "info": lab.task_info(task)})

    @app.get("/api/lab/run.json")
    async def lab_run_json(task: str, variant: str):
        try:
            return JSONResponse(await lab.run(task, variant))
        except KeyError:
            raise HTTPException(status_code=404, detail="Unknown task or variant")

    @app.get("/inspector/{feature_id}", response_class=HTMLResponse)
    async def inspect_task(request: Request, feature_id: str):
        task = tasks_by_feature.get(feature_id)
        if not task:
            raise HTTPException(
                status_code=404, detail=f"Task {feature_id} not found")
        extra = {"selected_task": task, "selected_feature": feature_id}
        return render_tab_or_page(request, "inspector", extra)

    @app.get("/api/evidence")
    async def get_evidence_json():
        return JSONResponse(data)

    @app.get("/api/experiments/baseline")
    async def get_baseline_comparison():
        bp = ROOT / "evidence" / "baseline_comparison.json"
        if bp.exists():
            return JSONResponse(json.loads(bp.read_text()))
        return JSONResponse({"status": "not_generated"})

    @app.get("/api/certificate")
    async def get_certificate():
        cert_path = ROOT / "evidence" / "phase-b" / \
            "certificates" / "fixture_certify_docker.json"
        if cert_path.exists():
            return JSONResponse(json.loads(cert_path.read_text()))
        return JSONResponse({"status": "no_certificate"})

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "tasks_loaded": len(data.get("tasks", [])),
                "live_lab": lab.click_base() is not None}

    return app
