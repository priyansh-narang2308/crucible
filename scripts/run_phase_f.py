#!/usr/bin/env python
"""Phase F (Track 1, pallets/click): discovery and approval.

    discover  --repo ../click --manual factory/click/manual_candidates.json
              --census build/phase-f/spike/summary.json [--upstream origin/main]
    approve   --repo ../click --candidate M1 --approver human:<id> --quote "<exact words>"
    factory   --repo ../click --feature M1 [--jobs 4] [--no-harbor]

discover: AST intel -> detectors D1-D5 + labelled manual candidates -> ranking, then an
automated upstream check: each candidate's terms are searched in the source at the base
commit and at the upstream ref (git grep, no network). A hit on the upstream ref rejects the
candidate ("must not exist upstream"); a hit at the base means it already exists. Output:
build/phase-f/click/discovery/{intel,discovery}.json and discovery.md.

The test-suite health check reuses the Phase F1 census (the task image, the repository's own
pytest config, 3 runs, no network) instead of the generic baseline.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from crucible import discover as D  # noqa: E402
from crucible import intel as I  # noqa: E402

WORK = Path(__file__).resolve().parents[1] / "build/phase-f/click/discovery"


def git(repo: Path, *a: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)


def upstream_hits(repo: Path, ref: str, terms: list[str]) -> dict[str, list[str]]:
    out = {}
    for term in terms:
        r = git(repo, "grep", "-n", "-i", "-F", term, ref, "--", "src")
        hits = [ln.split(":", 1)[1] if ln.startswith(ref + ":") else ln for ln in r.stdout.splitlines()]
        if hits:
            out[term] = hits[:5]
    return out


def stage_discover(a) -> dict:
    repo = a.repo.resolve()
    WORK.mkdir(parents=True, exist_ok=True)
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    up = git(repo, "rev-parse", a.upstream).stdout.strip()
    if not up:
        raise SystemExit(f"upstream ref {a.upstream!r} not found in {repo}")
    intel = I.analyse(repo)
    I.write(intel, WORK / "intel.json")
    manual = json.loads(a.manual.read_text())
    disc = D.discover(intel, manual)
    census = json.loads(a.census.read_text())
    c = census["steps"]["census"]
    disc["suite_health"] = {"source": "phase-f1 census (task image, repo pytest config, 3 runs, no network)",
                            "base_commit": census["base_commit"], "stable_pass": c["stable_pass"],
                            "flaky": len(c["flaky"]),
                            "failing": sum(1 for v in c["not_passing"].values() if v != "skipped"),
                            "healthy": census["base_commit"] == base and not c["flaky"]
                            and all(v == "skipped" for v in c["not_passing"].values())}
    disc["upstream"] = {"base_commit": base, "upstream_ref": a.upstream, "upstream_commit": up,
                        "commits_after_base": int(git(repo, "rev-list", "--count", f"{base}..{up}").stdout or 0)}
    for cand in disc["candidates"]:
        terms = cand.get("upstream_terms", [])
        at_base, at_up = upstream_hits(repo, base, terms), upstream_hits(repo, up, terms)
        cand["upstream_auto"] = {"terms": terms, "hits_at_base": at_base, "hits_upstream": at_up}
        if at_up:
            cand["rejected"].append(f"exists upstream ({a.upstream}): {sorted(at_up)}")
        elif at_base:
            cand["rejected"].append(f"already exists at the base commit: {sorted(at_base)}")
    live = [x for x in disc["candidates"] if not x["rejected"]]
    live.sort(key=lambda x: (-x["total"], -x["scores"]["independent_testability"]["score"],
                             -x["scores"]["edge_case_richness"]["score"]))
    disc["ranking"] = [x["id"] for x in live]
    disc["recommended"] = disc["ranking"][0] if live else None
    disc["generated_by"] = "deterministic detectors D1-D5 + labelled manual candidates + git-grep upstream check (no model)"
    # discovery_sha256 binds approvals; recompute after the upstream check altered the record
    disc.pop("discovery_sha256", None)
    import hashlib
    disc["discovery_sha256"] = hashlib.sha256(json.dumps(disc, sort_keys=True).encode()).hexdigest()
    (WORK / "discovery.json").write_text(json.dumps(disc, indent=1, sort_keys=True))
    (WORK / "discovery.md").write_text(to_markdown(disc))
    print(json.dumps({"detected": sum(1 for x in disc["candidates"] if x["detector"] != "manual"),
                      "manual": sum(1 for x in disc["candidates"] if x["detector"] == "manual"),
                      "ranking": disc["ranking"], "suite_health": disc["suite_health"],
                      "discovery_sha256": disc["discovery_sha256"][:12]}, indent=1))
    return disc


def to_markdown(d: dict) -> str:
    u = d["upstream"]
    out = ["# Discovery: pallets/click", "",
           f"base `{u['base_commit']}`; upstream `{u['upstream_ref']}` = `{u['upstream_commit'][:12]}` "
           f"({u['commits_after_base']} commits after the base)  ",
           f"suite health: {d['suite_health']['stable_pass']} stable pass, {d['suite_health']['flaky']} flaky, "
           f"{d['suite_health']['failing']} failing -> {'healthy' if d['suite_health']['healthy'] else 'NOT healthy'}  ",
           f"discovery_sha256 `{d['discovery_sha256']}`", "",
           "| Rank | Id | Candidate | Area | Total /40 | Upstream (auto) | Rejected |", "|---|---|---|---|---|---|---|"]
    rank = {cid: i + 1 for i, cid in enumerate(d["ranking"])}
    for c in sorted(d["candidates"], key=lambda c: rank.get(c["id"], 99)):
        ua = c.get("upstream_auto", {})
        up = "absent" if not ua.get("hits_upstream") and not ua.get("hits_at_base") else "PRESENT"
        out.append(f"| {rank.get(c['id'], '-')} | {c['id']} | {c['title']} | {c.get('area', c.get('kind'))} | "
                   f"{c['total']} | {up} | {'; '.join(c['rejected']) or '-'} |")
    out += ["", "## Scores", ""]
    for c in d["candidates"]:
        out.append(f"### {c['id']}: {c['title']} ({c['total']}/40)")
        out.append("")
        out.append(c["summary"])
        out.append("")
        out.append(f"* refs: {', '.join('`' + r + '`' for r in c['refs'])}")
        out.append(f"* upstream (manual note): {c.get('upstream_check', '-')}")
        for k, v in c["scores"].items():
            out.append(f"* {k}: **{v['score']}**, {v['why']}")
        out.append("")
    return "\n".join(out) + "\n"


FACTORY = Path(__file__).resolve().parents[1] / "factory/click"
HARBOR = Path(__file__).resolve().parents[1] / ".venv-harbor025/bin/harbor"


def requirements(repo: Path) -> str:
    r = subprocess.run(["uv", "export", "--frozen", "--no-hashes", "--no-emit-project", "--only-group", "tests",
                        "--no-header", "--no-annotate", "--directory", str(repo)], capture_output=True, text=True)
    return "".join(ln + "\n" for ln in r.stdout.splitlines() if ln.strip() and not ln.startswith(("-e", "#")))


def stage_factory(a) -> dict:
    import shutil
    from concurrent.futures import ThreadPoolExecutor

    import yaml

    from crucible import attribution as A
    from crucible import specfactory as SF
    from crucible import specpack as S
    from crucible import twingen as TG

    repo, feat = a.repo.resolve(), a.feature
    disc = json.loads((WORK / "discovery.json").read_text())
    log = WORK.parent / "feature_approvals.jsonl"
    if feat not in D.approvals(log, disc):
        raise SystemExit(f"{feat} has no recorded human approval for discovery {disc['discovery_sha256'][:12]}")
    approval = next(json.loads(ln) for ln in log.read_text().splitlines() if json.loads(ln)["candidate"] == feat
                    and json.loads(ln)["discovery_sha256"] == disc["discovery_sha256"])
    base = disc["upstream"]["base_commit"]
    if git(repo, "rev-parse", "HEAD").stdout.strip() != base or git(repo, "status", "--porcelain").stdout.strip():
        raise SystemExit("repo must be a clean checkout of the base commit")
    fdir = FACTORY / feat
    contract = yaml.safe_load((fdir / "contract.yaml").read_text())
    test_rel = contract["feature_test_file"]
    test_src = fdir / "tests" / Path(test_rel).name
    name_req = SF.validate(contract, test_src)
    feat_req = {f"{test_rel}::{n}": r for n, r in name_req.items()}
    ref_overlay = fdir / "reference"
    ref_changes = SF.overlay_changes(ref_overlay)
    ref_patch = SF.make_patch(repo, base, ref_changes)
    run = WORK.parent / "runs" / feat
    if run.exists():
        shutil.rmtree(run)
    run.mkdir(parents=True)
    summary = {"schema": "crucible-spec-factory/1", "feature": feat, "task_id": contract["task_id"],
               "base_commit": base, "discovery_sha256": disc["discovery_sha256"],
               "approval": {k: approval[k] for k in ("candidate", "approver", "quote", "entry_sha256")},
               "model_calls": 0, "steps": {}}

    def save():
        (run / "summary.json").write_text(json.dumps(summary, indent=1))

    req_txt = requirements(repo)
    common = dict(repo="pallets/click", repo_url="https://github.com/pallets/click.git", base_commit=base,
                  base_ref="8.5.1", license="BSD-3-Clause", requirements=req_txt, pristine_root=repo)
    feature_tests = {test_rel: test_src.read_text()}
    instruction = (fdir / "instruction.md").read_text()
    proto = S.SpecTask(task_id=contract["task_id"], instruction=instruction, solution_patch=ref_patch,
                       feature_tests=feature_tests, fail_to_pass=list(feat_req), pass_to_pass=["x"], **common)
    image = SF.build_image(proto, run / "env")
    cen = SF.census(image, WORK.parent / "census")
    if cen["flaky"] or cen["failing"]:
        raise SystemExit(f"suite not healthy at base: flaky={len(cen['flaky'])} failing={len(cen['failing'])}")
    summary["steps"]["census"] = {"image": image, "stable_pass": len(cen["stable_pass"]), "flaky": 0, "failing": 0}

    # 4. split feature tests by running them at base and with the reference
    prov = S.build(S.SpecTask(task_id=contract["task_id"], instruction=instruction, solution_patch=ref_patch,
                              feature_tests=feature_tests, fail_to_pass=list(feat_req),
                              pass_to_pass=cen["stable_pass"], **common), run / "provisional")
    env = SF.Env(image, prov / "tests")
    b, r = env.run(None, run / "split-base"), env.run(ref_patch, run / "split-reference")
    if b["status"] != "ok" or r["status"] != "ok":
        raise SystemExit(f"split run failed: base={b['status']} reference={r['status']}")
    ref_broken = [t for t in feat_req if r["outcomes"].get(t) != "passed"]
    reg_broken = r["grading"]["pass_to_pass"]["broken"]
    if ref_broken or reg_broken:
        raise SystemExit(f"reference fails feature tests {ref_broken} or breaks {reg_broken} regression tests")
    f2p = [t for t in feat_req if b["outcomes"].get(t) != "passed"]
    guards = [t for t in feat_req if b["outcomes"].get(t) == "passed"]
    summary["steps"]["split"] = {"feature_tests": len(feat_req), "fail_to_pass": len(f2p), "guards": guards,
                                 "per_requirement": {rq: sum(1 for t in f2p if feat_req[t] == rq)
                                                     for rq in contract["requirements"]}}
    if any(v == 0 for v in summary["steps"]["split"]["per_requirement"].values()):
        raise SystemExit("a requirement has no fail_to_pass test")

    # 5. final package
    out = WORK.parent / "tasks" / contract["task_id"]
    if out.exists():
        shutil.rmtree(out)
    task = S.SpecTask(task_id=contract["task_id"], instruction=instruction, solution_patch=ref_patch,
                      feature_tests=feature_tests, fail_to_pass=f2p, pass_to_pass=cen["stable_pass"] + guards,
                      metadata={"feature": feat, "title": contract["title"], "discovery_sha256": disc["discovery_sha256"],
                                "approval_entry_sha256": approval["entry_sha256"],
                                "requirements": sorted(contract["requirements"]),
                                "guard_tests": len(guards)}, **common)
    S.build(task, out)
    env = SF.Env(image, out / "tests")

    # 6. local verification
    vb, vr = env.run(None, run / "verify-base"), env.run(ref_patch, run / "verify-reference")
    summary["steps"]["verify"] = {"base_reward": vb.get("grading", {}).get("reward"),
                                  "reference_reward": vr.get("grading", {}).get("reward")}
    save()
    if summary["steps"]["verify"] != {"base_reward": 0.0, "reference_reward": 1.0}:
        raise SystemExit(f"local verification failed: {summary['steps']['verify']}")

    # 7. mutation testing
    TG.generate(ref_overlay, TG.load_specs(fdir / "twins.json"), run / "twin-overlays")
    specs = TG.load_specs(fdir / "twins.json")
    mutants = SF.generate_mutants(ref_overlay, ref_patch)
    jobs = []
    for s in specs:
        jobs.append(("twin", s.twin_id, s, SF.make_patch(repo, base, SF.overlay_changes(run / "twin-overlays" / s.twin_id))))
    for m in mutants:
        jobs.append(("mutant", m["mutant_id"], m, SF.make_patch(repo, base, {**ref_changes, m["file"]: m["content"]})))

    def one(job):
        kind, jid, spec, patch = job
        return kind, jid, spec, env.run(patch, run / kind / jid)

    twins, muts = [], []
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for kind, jid, spec, res in ex.map(one, jobs):
            if kind == "twin":
                reward, detail = SF.detail_for(res, feat_req, task.pass_to_pass)
                tr = A.classify(jid, spec.target, reward, detail)
                twins.append({"twin_id": jid, "target": spec.target, "population": spec.population,
                              "rationale": spec.rationale, "classification": tr.classification,
                              "reward": res.get("grading", {}).get("reward"),
                              "failing_target": tr.failing_target_only + tr.failing_shared, "failing_other": tr.failing_other,
                              "failing_regression": tr.failing_regression[:10]})
            else:
                c = SF.classify_mutant(res, feat_req, task.pass_to_pass)
                muts.append({k: spec[k] for k in ("mutant_id", "file", "line", "operator", "old", "new")} | c
                            | {"reward": res.get("grading", {}).get("reward")})
    killed = [m for m in muts if m["result"] == "killed"]
    valid = [m for m in muts if m["result"] != "invalid"]
    summary["steps"]["twins"] = {"n": len(twins), "by_class": {c: sum(1 for t in twins if t["classification"] == c)
                                 for c in ("attributed", "collateral", "misattributed", "survived", "invalid")},
                                 "per_requirement": {rq: [t["classification"] for t in twins if t["target"] == rq]
                                                     for rq in contract["requirements"]}, "items": twins}
    summary["steps"]["mutants"] = {"generated": len(muts), "valid": len(valid), "killed": len(killed),
                                   "killed_by_feature_tests": sum(1 for m in killed if not m["killed_only_by_regression"]),
                                   "survived": [m for m in muts if m["result"] == "survived"],
                                   "mutation_score": round(len(killed) / len(valid), 3) if valid else None,
                                   "items": muts}
    save()

    # 8. Harbor 0.25, organisers' exact commands
    if not a.no_harbor:
        for agent, expect in (("nop", 0.0), ("oracle", 1.0)):
            h = SF.harbor_run(HARBOR, out, agent, run / "harbor" / agent)
            h["expected"], h["pass"] = expect, h["rewards"] == [expect] and not h["errors"]
            summary["steps"]["harbor_" + agent] = h
            save()
    print(json.dumps({k: (v if k not in ("twins", "mutants") else {x: y for x, y in v.items() if x != "items"})
                      for k, v in summary["steps"].items()}, indent=1)[:6000])
    return summary


def stage_approve(a) -> None:
    disc = json.loads((WORK / "discovery.json").read_text())
    if a.candidate not in disc["ranking"]:
        raise SystemExit(f"{a.candidate} is not a live (non-rejected) candidate")
    print(json.dumps(D.record_approval(WORK.parent / "feature_approvals.jsonl", disc, a.candidate,
                                       a.approver, a.quote), indent=1))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["discover", "approve", "factory"])
    ap.add_argument("--feature")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--no-harbor", action="store_true")
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--manual", type=Path)
    ap.add_argument("--census", type=Path)
    ap.add_argument("--upstream", default="origin/main")
    ap.add_argument("--candidate")
    ap.add_argument("--approver")
    ap.add_argument("--quote")
    a = ap.parse_args()
    if a.stage == "discover":
        stage_discover(a)
    elif a.stage == "factory":
        stage_factory(a)
    else:
        stage_approve(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
