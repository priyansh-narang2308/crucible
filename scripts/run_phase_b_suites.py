"""Run the Phase B test suites SEPARATELY and preserve raw evidence.

    uv run python scripts/run_phase_b_suites.py [--only NAME ...]

For each suite: raw pytest log, JUnit XML, and counts (collected/passed/failed/skipped/errors).
Tests whose names end in _RESIDUAL demonstrate attacks that still succeed; they are counted
separately and never as security passes. Writes evidence/phase-b/suites/ and summary.{json,md}.
"""
import argparse
import datetime as dt
import json
import platform
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence" / "phase-b" / "suites"

SUITES = [
    ("1-unit", "Pure unit suite", ["tests/unit"]),
    ("2-role-information-flow", "Role-information-flow suite", ["tests/flow"]),
    ("3-holdout-integrity", "Holdout-integrity suite", ["tests/holdout_gate"]),
    ("4-reviewer-independence", "Reviewer-independence suite", ["tests/reviewers"]),
    ("5-repair-offline-replay", "Repair-loop offline replay suite", ["tests/repair/test_repair_loop_replay.py"]),
    ("6-security-attacks", "Security attack suite (Docker)",
     ["tests/security/test_verifier_attacks.py", "tests/security/test_regression_observation.py"]),
    ("7-docker-verifier", "Docker verifier suite",
     ["tests/security/test_certify_fixture.py", "tests/security/test_src_layout.py",
      "tests/repair/test_repair_docker.py"]),
    ("8-e2e-cli", "Fixture end-to-end CLI suite (Docker)", ["tests/e2e"]),
]


def sh(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception as e:  # noqa: BLE001
        return f"unavailable ({type(e).__name__})"


def environment() -> dict:
    import importlib.metadata as md
    imgs = {}
    for tag in ("crucible-fixture-verifier:test", "crucible-fixture-repair:test", "crucible-fixture-e2e:test"):
        imgs[tag] = sh(["docker", "image", "inspect", "-f", "{{.Id}}", tag]) or "absent"
    return {"python": sys.version.split()[0], "platform": platform.platform(),
            "pytest": md.version("pytest"), "harbor": md.version("harbor"),
            "docker_server": sh(["docker", "version", "-f", "{{.Server.Version}}"]),
            "docker_cpus": sh(["docker", "info", "-f", "{{.NCPU}}"]),
            "git_commit": sh(["git", "-C", str(ROOT), "rev-parse", "HEAD"]),
            "git_dirty": bool(sh(["git", "-C", str(ROOT), "status", "--porcelain"])),
            "verifier_images": imgs,
            "anthropic_api_calls": 0, "note": "No live model calls are made by any suite."}


def counts(junit: Path) -> dict:
    root = ET.parse(junit).getroot()
    c = {"collected": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0,
         "residual_demonstrations": [], "failures": []}
    for tc in root.iter("testcase"):
        c["collected"] += 1
        name = f"{tc.get('classname')}::{tc.get('name')}"
        kids = {ch.tag: ch for ch in tc}
        if "failure" in kids:
            c["failed"] += 1
            c["failures"].append({"test": name, "type": "assertion" if "Assert" in (kids["failure"].get("message") or "")
                                  else "failure", "message": (kids["failure"].get("message") or "")[:300]})
        elif "error" in kids:
            c["errors"] += 1
            c["failures"].append({"test": name, "type": "error", "message": (kids["error"].get("message") or "")[:300]})
        elif "skipped" in kids:
            c["skipped"] += 1
            c["failures"].append({"test": name, "type": "skipped", "message": (kids["skipped"].get("message") or "")[:300]})
        else:
            c["passed"] += 1
            if tc.get("name", "").endswith("_RESIDUAL"):
                c["residual_demonstrations"].append(name)
    return c


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "environment": environment(), "suites": {}}
    sp = OUT.parent / "summary.json"
    if a.only and sp.exists():
        summary["suites"] = json.loads(sp.read_text()).get("suites", {})
    for key, title, paths in SUITES:
        if a.only and key not in a.only:
            continue
        d = OUT / key
        d.mkdir(parents=True, exist_ok=True)
        junit = d / "junit.xml"
        t0 = dt.datetime.now()
        p = subprocess.run([sys.executable, "-m", "pytest", *paths, "-p", "no:cacheprovider", "-rA",
                            f"--junitxml={junit}", "-o", "junit_family=xunit2"], cwd=ROOT,
                           capture_output=True, text=True)
        (d / "pytest.log").write_text(p.stdout + "\n--- stderr ---\n" + p.stderr)
        c = counts(junit) if junit.exists() else {"error": "no junit"}
        c.update(title=title, paths=paths, exit_code=p.returncode,
                 seconds=round((dt.datetime.now() - t0).total_seconds(), 1))
        summary["suites"][key] = c
        print(f"{key:28s} rc={p.returncode} " + " ".join(f"{k}={c.get(k)}" for k in
                                                          ("collected", "passed", "failed", "errors", "skipped")))
    sp.write_text(json.dumps(summary, indent=1, sort_keys=True))
    rows = ["| Suite | Collected | Passed | Failed | Errors | Skipped | Residual demos | Exit | Seconds |",
            "|---|---|---|---|---|---|---|---|---|"]
    for key, c in sorted(summary["suites"].items()):
        rows.append(f"| {c['title']} | {c['collected']} | {c['passed']} | {c['failed']} | {c['errors']} | "
                    f"{c['skipped']} | {len(c['residual_demonstrations'])} | {c['exit_code']} | {c['seconds']} |")
    env = summary["environment"]
    md = ["# Phase B test summary", "", f"Generated {summary['generated']} at commit `{env['git_commit']}`"
          f"{' (dirty tree)' if env['git_dirty'] else ''}.", "",
          *rows, "",
          "Residual demonstrations are tests ending in `_RESIDUAL`: they PASS when an attack still succeeds. "
          "They are evidence of open vulnerabilities, not security passes.", "",
          "## Environment", "", "```json", json.dumps(env, indent=1, sort_keys=True), "```", ""]
    for key, c in sorted(summary["suites"].items()):
        if c.get("failures"):
            md += [f"## Non-passing in {c['title']}", ""] + [f"- `{f['test']}` ({f['type']}): {f['message']}"
                                                              for f in c["failures"]] + [""]
    (OUT.parent / "summary.md").write_text("\n".join(md))
    return 0 if all(c.get("exit_code") == 0 for c in summary["suites"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
