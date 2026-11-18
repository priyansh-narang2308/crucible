"""Structured experiment report from one or more certificates (+ cost ledger). JSON is the
source of truth; Markdown is rendered from it. Every number comes from a certificate; nothing
is computed that the certificate does not support."""
from __future__ import annotations

import json
from pathlib import Path


def summarize(cert: dict) -> dict:
    reqs = cert["requirements"]
    return {
        "run_id": cert.get("run_id"), "label": cert.get("label"),
        "task_status": cert.get("task_status", {}).get("status"),
        "task_reasons": cert.get("task_status", {}).get("reasons", []),
        "repo_commit": ((cert.get("provenance") or {}).get("repository") or {}).get("commit"),
        "verifier_image_id": cert.get("verifier_identity", {}).get("verifier_image_id"),
        "reference_reward": cert["reference"].get("reward"), "base_reward": cert["base"].get("reward"),
        "requirements": {k: {"status": v["status"], "witnesses": v["twin_counts"].get("witnesses"),
                             "required": v["twin_counts"].get("required_witnesses")} for k, v in reqs.items()},
        "twins": {c: sum(1 for t in cert["twins"] if t["classification"] == c)
                  for c in ("attributed", "collateral", "misattributed", "survived", "invalid")},
        "discovery": cert["discovery"]["counts"], "holdout": cert["holdout"]["counts"],
        "review_independent": cert["review"]["independent"],
        "residuals": [r["id"] for r in cert.get("residuals", [])],
        "leaks": cert.get("package_leak_scan", []),
    }


def build(certs: list[dict], cost: dict | None = None, *, title: str = "Crucible experiment report") -> dict:
    rows = [summarize(c) for c in certs]
    by = {}
    for r in rows:
        by[r["task_status"]] = by.get(r["task_status"], 0) + 1
    return {"title": title, "n_tasks": len(rows), "task_status_counts": by, "tasks": rows,
            "cost": cost or {"note": "no cost ledger supplied"},
            "labels": sorted({r["label"] for r in rows}),
            "caveat": "FIXTURE results are not results on the supplied repository" if any(
                r["label"] == "FIXTURE" for r in rows) else None}


def to_markdown(rep: dict) -> str:
    out = [f"# {rep['title']}", "", f"Tasks: {rep['n_tasks']} — status counts: {rep['task_status_counts']}", ""]
    if rep.get("caveat"):
        out += [f"> **{rep['caveat']}**", ""]
    for t in rep["tasks"]:
        out += [f"## {t['run_id']} [{t['label']}] — {t['task_status']}", "",
                f"- repo commit `{t['repo_commit']}`, verifier `{t['verifier_image_id']}`",
                f"- reference reward {t['reference_reward']}, base reward {t['base_reward']}",
                f"- independent review: {t['review_independent']}", "",
                "| requirement | status | witnesses / required |", "|---|---|---|"]
        out += [f"| {k} | {v['status']} | {v['witnesses']} / {v['required']} |" for k, v in t["requirements"].items()]
        h, d = t["holdout"], t["discovery"]
        out += ["", f"- twins: {t['twins']}",
                f"- discovery: attributed {d['adequacy_attributed']}, unresolved {d['unresolved_share']}",
                f"- holdout: attributed {h['adequacy_attributed']}, collateral {h['killed_collateral']}, "
                f"unresolved {h['unresolved_share']}",
                f"- residuals: {', '.join(t['residuals'])}"]
        if t["task_reasons"]:
            out += ["- why not certified: " + "; ".join(t["task_reasons"])]
        out.append("")
    c = rep["cost"]
    out += ["## Cost", "", f"```json\n{json.dumps(c, indent=1)}\n```", ""]
    return "\n".join(out)


def write(rep: dict, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    j, m = out_dir / "report.json", out_dir / "report.md"
    j.write_text(json.dumps(rep, indent=1, sort_keys=True))
    m.write_text(to_markdown(rep))
    return j, m
