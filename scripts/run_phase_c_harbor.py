"""Phase C: run the complete Harbor workflow on the SYNTHETIC depquota fixture (and minishop for
the dataset experiment). Every trial here is a real `harbor` 0.26.0 job; no model is called
(agents: oracle and nop only). Output: build/phase-c/<run_id>/ (copied to evidence/phase-c by
scripts/build_phase_c_evidence.py)."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from crucible import contract as C  # noqa: E402
from crucible import profile as P  # noqa: E402
from crucible.harborx import factory, workflow  # noqa: E402
from crucible.package import make_patch  # noqa: E402

DQ = ROOT / "fixtures" / "depquota"
DQ_REG = ["tests/test_quota.py::test_add_and_remaining", "tests/test_quota.py::test_negative_add_rejected",
          "tests/test_quota.py::test_limit_must_be_positive", "tests/test_quota.py::test_describe_uses_installed_humanize"]


def build_depquota(work: Path, run_id: str):
    repo = DQ / "repo"
    prof = P.profile_static(repo)
    req, notes = P.resolve_requirements(repo, prof)
    c = C.load(DQ / "contract.yaml")
    task, man = factory.build_harbor_task(
        work / "tasks" / "depquota", name="crucible/depquota-fixture", repo=repo,
        reference_overlay=DQ / "variants" / "reference", contract=c, regression_ids=DQ_REG, run_id=run_id,
        lint_dir=work / "lint", requirements=req, import_roots=tuple(prof.import_roots),
        extra_solutions={"twin_R2_gt": make_patch(repo, DQ / "variants" / "twin_R2_gt")}, label="SYNTHETIC FIXTURE")
    return task, man, c


def stricter_verifier(t: Path):
    """Verifier change for the regrade demo: S2c now expects remaining() == 2 (the oracle's
    recorded patch yields 1), so the same recorded agent output must now score 0."""
    p = t / "tests" / "hidden" / "expected.json"
    e = json.loads(p.read_text())
    e["S2c"]["left"]["value"] = 2
    p.write_text(json.dumps(e, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--no-repeat", action="store_true")
    a = ap.parse_args()
    work = ROOT / "build" / "phase-c" / a.run_id
    task, man, _ = build_depquota(work, a.run_id)
    strict = workflow.modified_verifier_copy(task, work / "tasks-regrade" / "depquota", stricter_verifier)
    ev = workflow.run_checks(task, work, prefix="dq", lint=man["lint"] | {"json_path": man["lint"]["json_path"]},
                             repeat=not a.no_repeat, extra_solutions=("twin_R2_gt",), regrade_with=strict)
    print(json.dumps([{k: g[k] for k in ("name", "status", "reasons")} for g in ev["gates"]], indent=1))


if __name__ == "__main__":
    main()
