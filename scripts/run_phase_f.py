#!/usr/bin/env python
"""Phase F (Track 1, pallets/click): discovery and approval.

    discover  --repo ../click --manual factory/click/manual_candidates.json
              --census build/phase-f/spike/summary.json [--upstream origin/main]
    approve   --repo ../click --candidate M1 --approver human:<id> --quote "<exact words>"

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


def stage_approve(a) -> None:
    disc = json.loads((WORK / "discovery.json").read_text())
    if a.candidate not in disc["ranking"]:
        raise SystemExit(f"{a.candidate} is not a live (non-rejected) candidate")
    print(json.dumps(D.record_approval(WORK.parent / "feature_approvals.jsonl", disc, a.candidate,
                                       a.approver, a.quote), indent=1))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["discover", "approve"])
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
    else:
        stage_approve(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
