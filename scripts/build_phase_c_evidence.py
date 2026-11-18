"""Copy one Phase C Harbor run (build/phase-c/<run_id>/) into evidence/phase-c/harbor-run/<run_id>/.

    .venv/bin/python scripts/build_phase_c_evidence.py --run-id <run_id>

Redactions (applied to every text file copied):
  * the absolute repository path -> "<repo>", the home directory -> "~"
  * e-mail addresses -> "<redacted-email>"; credential-shaped strings -> "<redacted-secret>"
  * env var NAMES are kept (they are names, never values: harborx.cli scrubs values before Harbor runs)
Exclusions:
  * tests/hidden/* in every task package is replaced by <file>.sha256 (hash only): the hidden
    scenario expectations are the task's answer key
  * the Crucible holdout directory (sealed mutants) and the repair packet are NOT copied; only
    certificate.json and the hash-only holdout ledger are
Refuses to overwrite an existing destination (evidence is immutable) and fails if anything
that looks like a home path, e-mail address or secret survives redaction."""
import argparse
import hashlib
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = str(Path.home())
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SECRET = re.compile(r"(sk-ant-[A-Za-z0-9_-]{8,}|sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})")
ALLOWED_EMAIL = {"noreply@anthropic.com"}
TEXT_SUFFIXES = {".json", ".jsonl", ".txt", ".log", ".md", ".toml", ".py", ".sh", ".yaml", ".yml", ".ini",
                 ".patch", ".sha256", ".ok", ".cfg", ""}
SKIP_DIRS = {"holdout", "__pycache__", ".pytest_cache"}
SKIP_FILES = {"repair_packet.md", "lock.json"}


def redact(s: str) -> str:
    s = s.replace(str(ROOT), "<repo>").replace(HOME, "~")
    s = EMAIL.sub(lambda m: m.group(0) if m.group(0) in ALLOWED_EMAIL else "<redacted-email>", s)
    return SECRET.sub("<redacted-secret>", s)


def is_text(p: Path) -> bool:
    if p.suffix not in TEXT_SUFFIXES and p.name not in {"Dockerfile"}:
        return False
    try:
        p.read_text()
        return True
    except UnicodeDecodeError:
        return False


def copy_tree(src: Path, dst: Path, stats: dict):
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if any(part in SKIP_DIRS for part in rel.parts) or p.name in SKIP_FILES or p.is_dir() or p.is_symlink():
            continue
        out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        if "hidden" in rel.parts and "tests" in rel.parts:
            out = out.with_name(out.name + ".sha256")
            out.write_text(hashlib.sha256(p.read_bytes()).hexdigest() + f"  {p.name}  (contents withheld: answer key)\n")
            stats["withheld"] += 1
        elif is_text(p):
            t = p.read_text()
            r = redact(t)
            stats["redacted_files"] += r != t
            out.write_text(r)
        else:
            shutil.copy2(p, out)
        stats["files"] += 1


def audit(dst: Path) -> list[str]:
    bad = []
    for p in dst.rglob("*"):
        if p.is_file() and is_text(p):
            t = p.read_text()
            if HOME in t or "/Users/" in t or SECRET.search(t) or any(e not in ALLOWED_EMAIL for e in EMAIL.findall(t)):
                bad.append(str(p.relative_to(dst)))
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    a = ap.parse_args()
    src = ROOT / "build" / "phase-c" / a.run_id
    dst = ROOT / "evidence" / "phase-c" / "harbor-run" / a.run_id
    if not src.exists():
        print(f"missing {src}")
        return 2
    if dst.exists():
        print(f"refusing: {dst} exists (evidence is immutable)")
        return 2
    stats = {"files": 0, "redacted_files": 0, "withheld": 0}
    for part in ("tasks", "tasks-regrade", "dataset", "lint", "logs", "jobs", "experiments", "claude-code-preflight"):
        if (src / part).exists():
            copy_tree(src / part, dst / part, stats)
    for f in ("harbor_evidence.json",):
        if (src / f).exists():
            (dst / f).write_text(redact((src / f).read_text()))
    for run in sorted((src / "certify" / "runs").glob("*")):
        for f in ("certificate.json", "holdout_ledger.jsonl"):
            if (run / f).exists():
                o = dst / "certify" / run.name / f
                o.parent.mkdir(parents=True, exist_ok=True)
                o.write_text(redact((run / f).read_text()))
    bad = audit(dst)
    print(stats, "audit:", bad or "clean")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
