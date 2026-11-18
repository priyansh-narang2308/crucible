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


def stage_discover(repo: Path) -> dict:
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
    disc = D.discover(intel)
    disc["baseline_healthy"] = healthy
    (w / "discovery.json").write_text(json.dumps(disc, indent=1, sort_keys=True))
    print(json.dumps({"baseline": {k: bl.get(k) for k in ("status", "runs", "n_tests")} |
                      {k: len(bl.get(k, [])) for k in ("stable_pass", "flaky", "stable_fail")},
                      "baseline_healthy": healthy, "ranking": disc["ranking"], "recommended": disc["recommended"]},
                     indent=1))
    return disc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["discover", "approve"])
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--candidate")
    ap.add_argument("--approver")
    ap.add_argument("--quote")
    a = ap.parse_args()
    if a.stage == "discover":
        stage_discover(a.repo)
    else:
        w = work_for(a.repo)
        disc = json.loads((w / "discovery.json").read_text())
        print(D.record_approval(w / "feature_approvals.jsonl", disc, a.candidate, a.approver, a.quote))


if __name__ == "__main__":
    main()
