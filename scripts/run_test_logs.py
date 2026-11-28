"""Run Crucible's own test suites folder by folder and write redacted logs for the submission.

Each tests/<suite> folder runs in its own pytest process (the folders have separate conftest
modules). Tests marked docker, harbor or realrepo are deselected unless --all is given, because
they need a running Docker daemon or Harbor. The home path and user name are redacted.

Usage: uv run python scripts/run_test_logs.py [--all]
Writes evidence/test-logs/<suite>.log and evidence/test-logs/SUMMARY.md.
"""
from __future__ import annotations

import datetime as dt
import getpass
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "evidence" / "test-logs"
HOME = str(Path.home())
USER = getpass.getuser()


def redact(s: str) -> str:
    return s.replace(HOME, "<HOME>").replace(USER, "<user>")


def main() -> int:
    run_all = "--all" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    rows, failed = [], False
    for suite in sorted(p for p in (ROOT / "tests").iterdir() if p.is_dir() and not p.name.startswith("__")):
        cmd = [sys.executable, "-m", "pytest", str(suite.relative_to(ROOT)), "-q", "-rs", "-p", "no:cacheprovider"]
        if not run_all:
            cmd += ["-m", "not docker and not harbor and not realrepo"]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        log = redact(f"$ {' '.join(cmd[1:])}\n\n{r.stdout}\n--- stderr ---\n{r.stderr}")
        (OUT / f"{suite.name}.log").write_text(log)
        last = next((ln for ln in reversed(r.stdout.splitlines()) if ln.strip()), "")
        if r.returncode == 5:  # no tests collected after deselection
            last = last or "no tests selected"
        elif r.returncode != 0:
            failed = True
        rows.append((suite.name, r.returncode, last.strip("= ").strip()))
        print(f"{suite.name:14s} exit={r.returncode} {last}")
    when = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Crucible test logs", "",
        f"Generated {when} by `scripts/run_test_logs.py`{' --all' if run_all else ''}.",
        "Each folder under `tests/` runs in its own pytest process.",
        "" if run_all else "Tests marked `docker`, `harbor` or `realrepo` were deselected (they need a running "
                           "Docker daemon or Harbor); their results are in the phase evidence folders.",
        "", "| Suite | Exit code | Result | Log |", "|---|---|---|---|",
    ]
    lines += [f"| `{n}` | {c} | {res} | [{n}.log]({n}.log) |" for n, c, res in rows]
    lines += ["", "Exit code 5 means every test in that folder needs Docker or Harbor and was deselected."]
    (OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
