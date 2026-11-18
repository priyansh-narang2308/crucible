"""Phase C evidence run against a CLEAN committed source tree.

    .venv/bin/python scripts/run_phase_c_suites.py            # refuses a dirty tree
    .venv/bin/python scripts/run_phase_c_suites.py --allow-dirty   # development only; recorded as dirty

Writes a NEW directory evidence/phase-c/runs/<commit12>/ (never overwrites an existing run, never
touches evidence/phase-b). Records commit, clean/dirty, source tree hash, Python, Harbor and
Docker versions, Docker image ids, and per-suite counts with raw logs and JUnit XML. The Phase C
Harbor integration categories run in ONE pytest process (they share real Harbor jobs) and are
counted per category from the JUnit classnames."""
import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_phase_b_suites as B  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

SUITES = [*B.SUITES,
          ("9-policy-approval", "Policy-approval suite (pre-flight 1)", ["tests/policy"]),
          ("10-harbor-phase-a-regression", "Harbor fixture regression (Phase A H1-H8, real harbor)", ["tests/harbor"]),
          ("11-harbor-integration", "Phase C Harbor integration, 14 categories (real harbor)", ["tests/harbor_c"]),
          ("12-phase-d-task-factory", "Phase D intel, discovery, contracts, twins", ["tests/phase_d"]),
          ("13-phase-e-intake", "Phase E intake and generalisation", ["tests/phase_e"])]


def git(*a) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()


def source_tree_sha256(commit: str) -> str:
    raw = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", commit], capture_output=True).stdout
    return hashlib.sha256(raw).hexdigest()


def docker_images() -> dict:
    out = subprocess.run(["docker", "images", "--format", "{{.Repository}}:{{.Tag}} {{.ID}}"], capture_output=True,
                         text=True).stdout.splitlines()
    return dict(x.split(" ", 1) for x in out if x.startswith(("crucible-", "python:3.12-slim")))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-dirty", action="store_true")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    dirty = git("status", "--porcelain", "--", ".", ":!evidence/phase-c/runs")
    if dirty and not a.allow_dirty:
        print("refusing: working tree is dirty\n" + dirty[:2000])
        return 2
    commit = git("rev-parse", "HEAD")
    out = ROOT / "evidence" / "phase-c" / "runs" / (commit[:12] + ("-dirty" if dirty else ""))
    if out.exists():
        print(f"refusing: {out} exists (evidence runs are immutable)")
        return 2
    out.mkdir(parents=True)
    os.environ["CRUCIBLE_PHASE_C_RUN"] = f"clean-{commit[:12]}" if not dirty else f"dirty-{commit[:12]}"
    import importlib.metadata as md
    prov = {"started": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "git_commit": commit, "working_tree": "dirty" if dirty else "clean", "git_tree": git("rev-parse", "HEAD^{tree}"),
            "source_tree_sha256": source_tree_sha256(commit), "python": sys.version.split()[0],
            "platform": platform.platform(), "harbor": md.version("harbor"), "pytest": md.version("pytest"),
            "docker_server": B.sh(["docker", "version", "-f", "{{.Server.Version}}"]),
            "harbor_build_dir": f"build/phase-c/{os.environ['CRUCIBLE_PHASE_C_RUN']}",
            "anthropic_api_calls": 0, "paid_model_calls": 0,
            "agents_used": ["oracle", "nop"], "docker_images_before": docker_images()}
    summary = {"provenance": prov, "suites": {}}
    for key, title, paths in SUITES:
        if a.only and key not in a.only:
            continue
        d = out / "suites" / key
        d.mkdir(parents=True)
        junit = d / "junit.xml"
        t0 = dt.datetime.now()
        p = subprocess.run([sys.executable, "-m", "pytest", *paths, "-p", "no:cacheprovider", "-rA",
                            f"--junitxml={junit}", "-o", "junit_family=xunit2"], cwd=ROOT, capture_output=True,
                           text=True, env=os.environ)
        (d / "pytest.log").write_text(p.stdout + "\n--- stderr ---\n" + p.stderr)
        c = B.counts(junit) if junit.exists() else {"error": "no junit"}
        c.update(title=title, paths=paths, exit_code=p.returncode, seconds=round((dt.datetime.now() - t0).total_seconds(), 1))
        if key == "11-harbor-integration" and junit.exists():
            import xml.etree.ElementTree as ET
            per = {}
            for tc in ET.parse(junit).getroot().iter("testcase"):
                cat = tc.get("classname", "").split(".")[-1]
                r = per.setdefault(cat, {"collected": 0, "passed": 0, "failed": 0, "skipped": 0})
                r["collected"] += 1
                kids = {ch.tag for ch in tc}
                r["failed" if kids & {"failure", "error"} else "skipped" if "skipped" in kids else "passed"] += 1
            c["categories"] = per
        summary["suites"][key] = c
        print(f"{key:32s} rc={p.returncode} " + " ".join(f"{k}={c.get(k)}" for k in
                                                          ("collected", "passed", "failed", "errors", "skipped")), flush=True)
    prov["finished"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    prov["docker_images_after"] = docker_images()
    # the run's own output directory is excluded; anything else changing mid-run is "dirty"
    prov["working_tree_after"] = "dirty" if git("status", "--porcelain", "--", ".", ":!evidence/phase-c/runs") else "clean"
    (out / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True))
    rows = ["| Suite | Collected | Passed | Failed | Errors | Skipped | Residual demos | Exit | Seconds |",
            "|---|---|---|---|---|---|---|---|---|"]
    tot = {"collected": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0}
    for key, c in summary["suites"].items():
        rows.append(f"| {c['title']} | {c['collected']} | {c['passed']} | {c['failed']} | {c['errors']} | "
                    f"{c['skipped']} | {len(c['residual_demonstrations'])} | {c['exit_code']} | {c['seconds']} |")
        for k in tot:
            tot[k] += c[k]
    md_ = ["# Phase C evidence run", "",
           f"Commit `{commit}`, working tree **{prov['working_tree']}** (after: {prov['working_tree_after']}).",
           f"Source tree sha256 (git archive): `{prov['source_tree_sha256']}`.", "",
           *rows, "", f"Total: {tot}", "",
           "`_RESIDUAL` tests pass when an attack still succeeds; they are not security passes.", ""]
    if "11-harbor-integration" in summary["suites"]:
        md_ += ["## Harbor integration categories", "", "| Category | Collected | Passed | Failed | Skipped |",
                "|---|---|---|---|---|"]
        for cat, r in sorted(summary["suites"]["11-harbor-integration"].get("categories", {}).items()):
            md_.append(f"| {cat} | {r['collected']} | {r['passed']} | {r['failed']} | {r['skipped']} |")
        md_.append("")
    md_ += ["## Provenance", "", "```json", json.dumps(prov, indent=1, sort_keys=True), "```", ""]
    (out / "summary.md").write_text("\n".join(md_))
    return 0 if all(c.get("exit_code") == 0 for c in summary["suites"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
