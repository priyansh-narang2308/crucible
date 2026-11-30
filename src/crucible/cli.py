"""crucible command line.

  crucible profile  REPO [--baseline] [--out profile.json]
  crucible package  --repo REPO --contract C.yaml --reference DIR --out DIR --name NAME
                    (--regression-ids FILE | --profile profile.json) [--import-root src]
  crucible certify  --task DIR --contract C.yaml --reference DIR --twins twins.yaml
                    --review-log review.jsonl --mutate FILE... --workdir DIR [--kind production]
                    [--policy certification.toml] [--team team.toml] [--authorship authorship.json]
                    [--repair-replay cassette.json | --repair-budget budget.toml]
  crucible review   --log review.jsonl --contract C.yaml --who TEAM_ID --action ACTION --data JSON
  crucible report   --cert CERT.json... [--cost ledger.jsonl] --out DIR
  crucible generate --repo REPO --seed SEED.md --workdir DIR (--budget budget.toml | --replay cassette.json)

`generate` makes LLM calls. It refuses to run without a team-written budget.toml unless
--replay is given, in which case it is fully offline and free.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml


def _load_contract(p: str) -> dict:
    from crucible import contract as C
    return C.load(Path(p))


def cmd_profile(a) -> int:
    import tempfile
    from crucible import profile as P
    from crucible import repo as R
    with tempfile.TemporaryDirectory() as td:
        snap = R.snapshot(Path(a.repo), Path(td) / "repo", allow_dirty=a.allow_dirty)
        prof = P.profile_static(Path(td) / "repo")
        req, notes = P.resolve_requirements(Path(td) / "repo", prof)
        if a.baseline:
            from crucible.package import PY_IMAGE
            prof.baseline = P.run_baseline(Path(td) / "repo", prof, req, base_image=PY_IMAGE, runs=a.runs)
    d = {**prof.to_dict(), "snapshot": snap.to_dict(), "requirements": req, "requirements_notes": notes}
    d["root"] = str(Path(a.repo).resolve())
    Path(a.out).write_text(json.dumps(d, indent=1, sort_keys=True))
    print(json.dumps({k: d[k] for k in ("dependency_manager", "import_roots", "packages", "test_framework",
                                         "version")} | {"baseline": (d.get("baseline") or {}).get("status")}))
    return 0


def cmd_package(a) -> int:
    from crucible.package import build_task
    contract = _load_contract(a.contract)
    req, roots = "", tuple(a.import_root or ["."])
    if a.profile:
        prof = json.loads(Path(a.profile).read_text())
        req = prof.get("requirements", "")
        roots = tuple(a.import_root or prof.get("import_roots") or ["."])
        ids = (prof.get("baseline") or {}).get("stable_pass")
        if ids is None and not a.regression_ids:
            print("profile has no baseline; pass --regression-ids or re-run `crucible profile --baseline`",
                  file=sys.stderr)
            return 2
    if a.regression_ids:
        ids = json.loads(Path(a.regression_ids).read_text())
    out = build_task(Path(a.out), name=a.name, repo=Path(a.repo), reference_overlay=Path(a.reference),
                     contract=contract, regression_ids=ids, requirements=req, import_roots=roots,
                     allow_dirty=a.allow_dirty)
    print(out)
    return 0


def _twins(path: str, reviewed: set[str] | None) -> dict:
    d = yaml.safe_load(Path(path).read_text()) or {}
    base = Path(path).parent
    out = {}
    for tid, v in (d.get("twins") or {}).items():
        ok = tid in reviewed if reviewed is not None else bool(v.get("reviewed", False))
        out[tid] = (v["target"], (base / v["path"]).resolve(), ok)
    ctl = {cid: (v["target"], (base / v["path"]).resolve()) for cid, v in (d.get("controls") or {}).items()}
    return {"twins": out, "controls": ctl}


def docker_rebuilder(base_task: Path, run_root: Path, image_prefix: str, kind: str,
                     timeout_env: int | None = None):
    """rebuild(contract, iteration, attempt) for the repair loop. The hidden suite is replaced
    wholesale from `contract`, so every rebuild starts from the original package."""
    from crucible.judgerun import DockerJudge, build_verifier_image
    from crucible.package import rebuild_hidden_suite

    def rebuild(contract, k, attempt):
        t = rebuild_hidden_suite(base_task, contract, run_root / f"iter{k}{attempt}" / "task")
        img = build_verifier_image(t, f"{image_prefix}-r{k}{attempt}:latest", kind=kind)
        return t, DockerJudge(img["tag"], timeout_env=timeout_env, kind=kind)
    return rebuild


def cmd_certify(a) -> int:
    from crucible import policy as PO
    from crucible import team as T
    from crucible.certify import certify
    from crucible.judgerun import DockerJudge, build_verifier_image
    from crucible.review import ReviewLog
    contract = _load_contract(a.contract)
    reg = T.load(Path(a.team) if a.team else None)
    log = ReviewLog(Path(a.review_log), registry=reg, authorship_file=Path(a.authorship) if a.authorship else None)
    review = log.to_review(contract)
    tw = _twins(a.twins, log.reviewed_twins(contract))
    task = Path(a.task)
    tag = a.image or f"crucible-verifier-{task.name.lower()}:latest"
    img = build_verifier_image(task, tag, kind=a.kind)
    repair = None
    if a.repair_replay or a.repair_budget:
        from crucible import llm as L
        wd = Path(a.workdir)
        ledger = L.CostLedger(wd / "repair_cost_ledger.jsonl")
        if a.repair_replay:
            prov = L.ReplayProvider(ledger, L.Cassette(Path(a.repair_replay)), model=a.model)
        else:
            prov = L.AnthropicProvider(ledger, L.Budget.load(Path(a.repair_budget)), model=a.model,
                                       cassette=L.Cassette(wd / "repair_cassette.json"))
        rebuild = docker_rebuilder(task, wd / "repair_builds" / (a.run_id or "run"), tag.split(":")[0], a.kind)
        repair = {"llm": prov, "rebuild": rebuild, "author_id": a.repair_author or f"model:{a.model}"}
    cert = certify(task_dir=task, contract=contract, review=review, repo=task / "environment" / "repo",
                   reference_overlay=Path(a.reference), twins=tw["twins"], controls=tw["controls"],
                   mutation_files=a.mutate, judge=DockerJudge(img["tag"], kind=a.kind), workdir=Path(a.workdir),
                   seed=a.seed, adjudication=log.adjudications(contract), min_twins=a.min_twins,
                   run_id=a.run_id, label=a.label, policy=PO.load(Path(a.policy) if a.policy else None),
                   registry=reg, authorship_file=Path(a.authorship) if a.authorship else None, repair=repair,
                   harbor_evidence=json.loads(Path(a.harbor_evidence).read_text()) if a.harbor_evidence else None)
    print(json.dumps({"run_dir": cert["run_dir"], "task_status": cert["task_status"]["status"],
                      "requirements": {k: v["status"] for k, v in cert["requirements"].items()}}))
    return 0 if cert["task_status"]["status"] == "CERTIFIED" else 1


def cmd_review(a) -> int:
    from crucible.review import ReviewLog
    from crucible import team as T
    e = ReviewLog(Path(a.log), registry=T.load(Path(a.team) if a.team else None),
                  authorship_file=Path(a.authorship) if getattr(a, "authorship", None) else None).record(
        contract=_load_contract(a.contract), who=a.who, action=a.action, **json.loads(a.data or "{}"))
    print(json.dumps(e))
    return 0


def cmd_harbor_check(a) -> int:
    from crucible.harborx import lint as LINT
    from crucible.harborx import workflow
    wd = Path(a.workdir)
    lr = LINT.lint(Path(a.task), wd / "lint", name="lint")
    if not lr.ok:
        print(json.dumps({"rejected": True, "lint": lr.to_dict()}, default=str))
        (wd / "harbor_evidence.json").write_text(json.dumps({"task_dir": a.task, "lint": lr.to_dict()}, default=str))
        return 2
    ev = workflow.run_checks(Path(a.task), wd, prefix=a.prefix, lint=lr.to_dict(), repeat=not a.no_repeat,
                             extra_solutions=tuple(a.solution),
                             regrade_with=Path(a.regrade_with) if a.regrade_with else None)
    print(json.dumps({g["name"]: g["status"] for g in ev["gates"]}))
    return 0 if all(g["status"] == "PASS" for g in ev["gates"]) else 1


def cmd_policy_approve(a) -> int:
    from crucible import policy as PO
    from crucible import team as T
    pol = PO.load(Path(a.policy) if a.policy else None)
    reg = T.load(Path(a.team) if a.team else None)
    e = PO.PolicyApprovals(pol.approvals_path, reg).record(pol, who=a.who, action=a.action, reason=a.reason)
    print(json.dumps(e))
    return 0


def cmd_report(a) -> int:
    from crucible import report as RP
    from crucible.llm import CostLedger
    certs = [json.loads(Path(p).read_text()) for p in a.cert]
    cost = CostLedger(Path(a.cost)).summary() if a.cost else None
    j, m = RP.write(RP.build(certs, cost), Path(a.out))
    print(j, m)
    return 0


def cmd_generate(a) -> int:
    from crucible import llm as L
    from crucible.pipeline import generate
    wd = Path(a.workdir)
    ledger = L.CostLedger(wd / "cost_ledger.jsonl")
    if a.replay:
        prov = L.ReplayProvider(ledger, L.Cassette(Path(a.replay)), model=a.model)
    else:
        budget = L.Budget.load(Path(a.budget or "budget.toml")) if getattr(a, "provider", "anthropic") != "ollama" else None
        prov = L.resolve_provider(getattr(a, "provider", "anthropic"), ledger, budget=budget,
                                  model=a.model, cassette=L.Cassette(wd / "cassette.json"))
    res = generate(prov, repo=Path(a.repo), seed=Path(a.seed).read_text(), workdir=wd)
    print(json.dumps(res, indent=1))
    return 0


def cmd_intake(a) -> int:
    from crucible import intake as IN
    r = IN.inspect(Path(a.repo))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "intake.json").write_text(json.dumps(r, indent=1, sort_keys=True))
    (out / "intake.md").write_text(IN.to_markdown(r))
    print(json.dumps({"verdict": r["verdict"], "blocks": [i["check"] for i in r["checklist"] if i["status"] == "BLOCK"],
                      "warns": [i["check"] for i in r["checklist"] if i["status"] == "WARN"]}, indent=1))
    return 0 if r["verdict"] != "BLOCK" else 2


def cmd_serve(a) -> int:
    import uvicorn
    from crucible.server import create_app
    app = create_app()
    print(f"Starting Crucible Workbench at http://{a.host}:{a.port}")
    uvicorn.run(app, host=a.host, port=a.port)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="crucible")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("serve", help="launch the Crucible Workbench UI (FastAPI + HTMX)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(fn=cmd_serve)
    p = sub.add_parser("intake", help="read-only compatibility report for an unfamiliar repository")
    p.add_argument("repo"); p.add_argument("--out", default="intake")
    p.set_defaults(fn=cmd_intake)
    p = sub.add_parser("profile")
    p.add_argument("repo"); p.add_argument("--out", default="profile.json")
    p.add_argument("--baseline", action="store_true"); p.add_argument("--runs", type=int, default=3)
    p.add_argument("--allow-dirty", action="store_true")
    p.set_defaults(fn=cmd_profile)
    p = sub.add_parser("package")
    for k in ("--repo", "--contract", "--reference", "--out", "--name"):
        p.add_argument(k, required=True)
    p.add_argument("--regression-ids"); p.add_argument("--profile"); p.add_argument("--import-root", action="append")
    p.add_argument("--allow-dirty", action="store_true")
    p.set_defaults(fn=cmd_package)
    p = sub.add_parser("certify")
    for k in ("--task", "--contract", "--reference", "--twins", "--review-log", "--workdir"):
        p.add_argument(k, required=True)
    p.add_argument("--mutate", nargs="+", required=True)
    p.add_argument("--kind", default="production", choices=["production", "fixture", "experiment"])
    p.add_argument("--image"); p.add_argument("--seed", type=int, default=0); p.add_argument("--run-id")
    p.add_argument("--min-twins", type=int, default=2); p.add_argument("--label")
    p.add_argument("--policy"); p.add_argument("--team"); p.add_argument("--authorship")
    p.add_argument("--repair-replay"); p.add_argument("--repair-budget")
    p.add_argument("--repair-author", help="team.toml identity of the repairer (default model:<model>)")
    p.add_argument("--model", default="claude-sonnet-5-5")
    p.add_argument("--harbor-evidence", help="harbor_evidence.json from `crucible harbor-check`")
    p.set_defaults(fn=cmd_certify)
    p = sub.add_parser("harbor-check", help="run a packaged task through Harbor 0.26.0: lint, oracle, nop, "
                                            "repeat runs, optional regrade; writes harbor_evidence.json")
    p.add_argument("--task", required=True); p.add_argument("--workdir", required=True)
    p.add_argument("--prefix", default="crucible"); p.add_argument("--no-repeat", action="store_true")
    p.add_argument("--solution", action="append", default=[], help="extra solution patch name to run via oracle")
    p.add_argument("--regrade-with", help="task dir with a changed verifier to regrade the oracle trial")
    p.set_defaults(fn=cmd_harbor_check)
    p = sub.add_parser("review")
    for k in ("--log", "--contract", "--who", "--action"):
        p.add_argument(k, required=True)
    p.add_argument("--data"); p.add_argument("--team"); p.add_argument("--authorship")
    p.set_defaults(fn=cmd_review)
    p = sub.add_parser("policy-approve", help="record a policy approval/revocation bound to the policy content hash")
    p.add_argument("--who", required=True); p.add_argument("--action", choices=["approve", "revoke"], default="approve")
    p.add_argument("--reason", default=""); p.add_argument("--policy"); p.add_argument("--team")
    p.set_defaults(fn=cmd_policy_approve)
    p = sub.add_parser("report")
    p.add_argument("--cert", nargs="+", required=True); p.add_argument("--cost"); p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_report)
    p = sub.add_parser("generate")
    for k in ("--repo", "--seed", "--workdir"):
        p.add_argument(k, required=True)
    p.add_argument("--budget"); p.add_argument("--replay"); p.add_argument("--model", default="claude-sonnet-5-5")
    p.add_argument("--provider", default="anthropic", choices=["anthropic", "openai", "gemini", "ollama"])
    p.set_defaults(fn=cmd_generate)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
