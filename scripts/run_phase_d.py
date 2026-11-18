"""Phase D vertical slice, stage by stage. Every stage writes inspectable artifacts under
build/phase-d/<repo>/ and is cached by content hash (the repository tree sha and the inputs),
so nothing is recomputed or silently reused after the repository or contract changes.

    .venv/bin/python scripts/run_phase_d.py discover --repo fixtures/lendlib/repo
    .venv/bin/python scripts/run_phase_d.py approve  --repo ... --candidate F3 --approver <id> --quote "..."

No model is called by these stages (budget is $0)."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from crucible import discover as D  # noqa: E402
from crucible import intel as I  # noqa: E402
from crucible import profile as P  # noqa: E402
from crucible.package import PY_IMAGE  # noqa: E402


def work_for(repo: Path) -> Path:
    return ROOT / "build" / "phase-d" / repo.resolve().parent.name


def stage_discover(repo: Path, manual: Path | None = None) -> dict:
    w = work_for(repo)
    w.mkdir(parents=True, exist_ok=True)
    sha = I.tree_sha256(repo)
    cache = w / "intel.json"
    if cache.exists() and json.loads(cache.read_text())["intel_sha256"] == sha:
        intel = json.loads(cache.read_text())
        print("intel: cached", sha[:12])
    else:
        intel = I.analyse(repo)
        I.write(intel, cache)
    prof = P.profile_static(repo)
    bl_path = w / "baseline.json"
    if bl_path.exists() and json.loads(bl_path.read_text()).get("intel_sha256") == sha:
        bl = json.loads(bl_path.read_text())
        print("baseline: cached")
    else:
        req, _ = P.resolve_requirements(repo, prof)
        bl = P.run_baseline(repo, prof, req, base_image=PY_IMAGE, runs=3, kind="fixture")
        bl["intel_sha256"] = sha
        bl_path.write_text(json.dumps(bl, indent=1, sort_keys=True))
    prof.baseline = bl
    P.write_profile(prof, w / "profile.json")
    healthy = bl.get("status") == "ok" and not bl.get("flaky") and not bl.get("stable_fail")
    disc = D.discover(intel, json.loads(manual.read_text()) if manual else None)
    disc["baseline_healthy"] = healthy
    (w / "discovery.json").write_text(json.dumps(disc, indent=1, sort_keys=True))
    print(json.dumps({"baseline": {k: bl.get(k) for k in ("status", "runs", "n_tests")} |
                      {k: len(bl.get(k, [])) for k in ("stable_pass", "flaky", "stable_fail")},
                      "baseline_healthy": healthy, "ranking": disc["ranking"], "recommended": disc["recommended"]},
                     indent=1))
    return disc


def stage_factory(repo: Path, feature: str, run_id: str) -> dict:
    """Contract -> extended validation -> twins -> Harbor package/lint -> oracle/nop/twin jobs
    -> certificate. Refuses to run without a recorded human approval of `feature`."""
    import yaml
    from crucible import contract as C
    from crucible import twingen as TG
    from crucible.certify import certify
    from crucible.harborx import factory, workflow
    from crucible.judgerun import DockerJudge, build_verifier_image
    from crucible.package import make_patch
    w = work_for(repo)
    fx = repo.parent
    disc = json.loads((w / "discovery.json").read_text())
    if feature not in D.approvals(w / "feature_approvals.jsonl", disc):
        raise SystemExit(f"no recorded human approval for {feature}")
    c = C.load(fx / f"contract_{feature}.yaml")
    rep = C.validate_extended(c, intel_sha256=disc["intel_sha256"], discovery=disc, approved_candidate=feature)
    if rep.errors:
        raise SystemExit(f"contract invalid: {rep.errors}")
    ref = fx / f"variants_{feature}" / "reference"
    specs = TG.load_specs(fx / f"twins_{feature}.json")
    tw_dir = w / run_id / "twins"
    TG.generate(ref, specs, tw_dir)
    bl = json.loads((w / "baseline.json").read_text())
    task, man = factory.build_harbor_task(
        w / run_id / "tasks" / f"lendlib-{feature}", name=f"crucible/lendlib-{feature.lower()}-fixture",
        repo=repo, reference_overlay=ref, contract=c, regression_ids=sorted(bl["stable_pass"]), run_id=run_id,
        lint_dir=w / run_id / "lint", import_roots=("src",), label="SYNTHETIC FIXTURE",
        extra_solutions={s.twin_id: make_patch(repo, tw_dir / s.twin_id) for s in specs})
    ev = workflow.run_checks(task, w / run_id, prefix=feature.lower(), lint=man["lint"], repeat=False,
                             extra_solutions=tuple(s.twin_id for s in specs))
    img = build_verifier_image(task, f"crucible-fixture-lendlib-{feature.lower()}-verifier:{run_id}", kind="fixture")
    twins = {s.twin_id: (s.target, tw_dir / s.twin_id, False) for s in specs}
    cert = certify(task_dir=task, contract=c, review=yaml.safe_load((fx / f"review_{feature}.yaml").read_text()),
                   repo=task / "environment" / "repo", reference_overlay=ref, twins=twins,
                   mutation_files=sorted(str(p.relative_to(ref)) for p in ref.rglob("*.py")),
                   judge=DockerJudge(img["tag"], timeout_env=60, kind="fixture"), workdir=w / run_id / "certify",
                   seed=20261118, label="SYNTHETIC FIXTURE", run_id=run_id, harbor_evidence=ev)
    out = {"validate_extended": {"errors": rep.errors, "warnings": rep.warnings},
           "harbor_gates": [{k: g[k] for k in ("name", "status", "reasons")} for g in ev["gates"]],
           "twins": cert["twins"], "task_status": cert["task_status"]}
    (w / run_id / "factory_summary.json").write_text(json.dumps(out, indent=1, sort_keys=True))
    print(json.dumps(out, indent=1)[:6000])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["discover", "approve", "factory"])
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--candidate")
    ap.add_argument("--approver")
    ap.add_argument("--quote")
    ap.add_argument("--feature")
    ap.add_argument("--manual", type=Path, help="JSON list of labelled manual candidates (when detectors find < 3)")
    ap.add_argument("--run-id")
    a = ap.parse_args()
    if a.stage == "discover":
        stage_discover(a.repo, a.manual)
    elif a.stage == "factory":
        stage_factory(a.repo, a.feature, a.run_id)
    else:
        w = work_for(a.repo)
        disc = json.loads((w / "discovery.json").read_text())
        print(D.record_approval(w / "feature_approvals.jsonl", disc, a.candidate, a.approver, a.quote))


if __name__ == "__main__":
    main()
