"""Copy one factory run's evidence into evidence/phase-f/click/<feature>/, redacted.

Usage: python scripts/collect_evidence.py M2 [--out DIR]

Layout (same as M1): task/ (the packaged task), factory_summary.json, factory.log,
harbor/<agent>/{harbor.stdout.log, grading.json, trial_result.json}.
The home directory and user name are replaced by <HOME> and <user>.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = str(Path.home())
USER = Path.home().name


def redact_bytes(data: bytes) -> bytes:
    return data.replace(HOME.encode(), b"<HOME>").replace(USER.encode(), b"<user>")


def copy(src: Path, dst: Path, redact: bool = True) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    data = src.read_bytes()
    dst.write_bytes(redact_bytes(data) if redact else data)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("feature")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    run = ROOT / "build/phase-f/click/runs" / a.feature
    summary = json.loads((run / "summary.json").read_text())
    out = a.out or ROOT / "evidence/phase-f/click" / a.feature
    if out.exists():
        shutil.rmtree(out)

    task = ROOT / "build/phase-f/click/tasks" / summary["task_id"]
    for f in sorted(p for p in task.rglob("*") if p.is_file()):
        # binary archives are copied verbatim (they hold only click's own tests)
        copy(f, out / "task" / f.relative_to(task), redact=f.suffix not in (".gz",))
    copy(run / "summary.json", out / "factory_summary.json")
    copy(ROOT / f"build/phase-f/factory-{a.feature}.log", out / "factory.log")

    for agent in ("nop", "oracle"):
        h = run / "harbor" / agent
        copy(h / "harbor.stdout.log", out / "harbor" / agent / "harbor.stdout.log")
        trials = [p for p in h.glob("*/*") if p.is_dir() and (p / "verifier").is_dir()]
        if len(trials) != 1:
            raise SystemExit(f"{agent}: expected 1 trial, found {len(trials)}")
        copy(trials[0] / "verifier/grading.json", out / "harbor" / agent / "grading.json")
        copy(trials[0] / "result.json", out / "harbor" / agent / "trial_result.json")

    leaks = [p for p in out.rglob("*") if p.is_file() and p.suffix != ".gz"
             and (HOME.encode() in p.read_bytes() or USER.encode() in p.read_bytes())]
    if leaks:
        raise SystemExit(f"unredacted: {leaks}")
    print(f"{a.feature}: {sum(1 for p in out.rglob('*') if p.is_file())} files -> {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")


if __name__ == "__main__":
    main()
