"""Curate Phase B evidence from build/ into evidence/phase-b/ (committed, non-sensitive).

Sealed holdout contents are redacted: per-item description, line, source and changed lines are
removed from certificates and ledgers; ids, classifications, attributions and counts remain.
"""
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "build" / "evidence"
OUT = ROOT / "evidence" / "phase-b"
sys.path.insert(0, str(ROOT / "src"))

REDACT = ("description", "line", "source", "changed_lines")


def redact_cert(c: dict) -> dict:
    c = json.loads(json.dumps(c))
    for x in (c.get("holdout") or {}).get("results") or []:
        for k in REDACT:
            x.pop(k, None)
    for e in c.get("ledger", []):
        if e.get("event") == "score_item":
            for k in REDACT:
                e["result"].pop(k, None)
    c["run_dir"] = os.path.relpath(c.get("run_dir", ""), ROOT)
    c["_redaction"] = "sealed holdout item descriptions/lines removed; ids, classes and counts kept"
    return c


def latest(pattern: str) -> Path | None:
    xs = sorted(glob.glob(str(pattern)), key=os.path.getmtime)
    return Path(xs[-1]) if xs else None


def certificates() -> list[str]:
    d = OUT / "certificates"
    d.mkdir(parents=True, exist_ok=True)
    done = []
    for name, p in [("fixture_certify_docker.json", latest(B / "certify" / "runs" / "*" / "certificate.json")),
                    ("fixture_cli_e2e.json", B / "e2e" / "certificate.json"),
                    ("fixture_cli_e2e_repair_replay.json", B / "e2e" / "certificate_repair.json"),
                    ("fixture_repair_docker.json", latest(B / "repair" / "runs" / "*" / "certificate.json"))]:
        if p and p.exists():
            c = redact_cert(json.loads(p.read_text()))
            (d / name).write_text(json.dumps(c, indent=1, sort_keys=True))
            done.append(name)
    return done


def repair_records() -> list[str]:
    d = OUT / "repair"
    d.mkdir(parents=True, exist_ok=True)
    run = latest(B / "repair" / "runs" / "*" / "certificate.json")
    out = []
    if run:
        it = run.parent / "repair" / "iterations.json"
        (d / "docker_iterations.json").write_text(it.read_text())
        out.append("docker_iterations.json")
    led = B / "repair" / "replay_ledger.jsonl"
    if led.exists():
        (d / "replay_cost_ledger.jsonl").write_text(led.read_text())
        out.append("replay_cost_ledger.jsonl")
    return out


def holdout_matrix() -> str:
    from crucible import policy as PO
    pol = PO.load()

    def r(c, n, **kw):
        return [{"classification": c, "mutant_id": f"{c}{i}", "req": kw.get("req"), "reason": kw.get("reason"),
                 "adjudication": kw.get("adj")} for i in range(n)]
    cases = {
        "100% detection (6 attributed)": r("attributed", 6, req="R1"),
        "partial detection (2 attributed, 2 collateral, 2 true misses)":
            r("attributed", 2, req="R1") + r("collateral", 2) + r("survived", 2, adj="true_miss"),
        "zero detection (6 adjudicated true misses)": r("survived", 6, adj="true_miss"),
        "all invalid (6 patch rejections)": r("invalid", 6, reason="patch_rejected_or_not_applied"),
        "all unresolved (6 unadjudicated survivors)": r("survived", 6),
        "empty holdout": [],
        "all timeouts (policy timeout=invalid)": r("invalid", 6, reason="timeout"),
        "denominator below minimum (4 attributed)": r("attributed", 4, req="R1"),
        "not executed": None,
    }
    rows = {}
    for name, res in cases.items():
        g = PO.holdout_gate(res, pol, executed=res is not None)
        rows[name] = {"status": g.status, "reasons": g.reasons,
                      "counts": g.evidence.get("counts"), "detection_share": g.evidence.get("detection_share"),
                      "attributed_share": g.evidence.get("attributed_share")}
    p = OUT / "holdout" / "holdout_gate_matrix.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"policy_sha256": pol.sha256, "cases": rows,
                             "note": "Executed by crucible.policy.holdout_gate on synthetic classification "
                                     "lists; the same cases are asserted in tests/holdout_gate."},
                            indent=1, sort_keys=True))
    return "holdout/holdout_gate_matrix.json"


def reviewer_demo() -> str:
    import tempfile
    from crucible import contract as C
    from crucible import team as T
    from crucible.review import ReviewError, ReviewLog
    contract = C.load(ROOT / "fixtures" / "minishop" / "contract.yaml")
    h = C.sha256_of(contract)
    team = f"""[rules]
reviewer_kind = "human"
reviewer_role = "contract_reviewer"
adjudicator_role = "adjudicator"
placeholder_prefix = "UNASSIGNED"
[[member]]
id = "demo-reviewer-a"
kind = "human"
roles = ["contract_reviewer", "adjudicator"]
[[member]]
id = "demo-reviewer-b"
kind = "human"
roles = ["contract_reviewer"]
[[member]]
id = "demo-author"
kind = "human"
roles = ["contract_reviewer", "adjudicator"]
[[contract]]
task_id = "minishop-discount-codes"
sha256 = "{h}"
authors = ["demo-author"]
"""
    with tempfile.TemporaryDirectory() as td:
        tp = Path(td) / "team.toml"
        tp.write_text(team)
        reg = T.load(tp)
        log = ReviewLog(Path(td) / "review.jsonl", registry=reg)
        steps = []
        for s in contract["scenarios"]:
            log.record(contract=contract, who="demo-reviewer-a", action="scenario_verdict", scenario=s["id"],
                       verdict="agree")
        log.record(contract=contract, who="demo-reviewer-b", action="scenario_verdict", scenario="S2a",
                   verdict="disagree", reason="reads the threshold as exclusive")
        r1 = log.to_review(contract)
        steps.append({"step": "two reviewers disagree on S2a", "S2a": r1["verdicts"]["S2a"],
                      "review_valid": C.validate_review(contract, r1).ok, "conflicts": r1["conflicts"]})
        try:
            log.record(contract=contract, who="demo-author", action="resolution", of="scenario_verdict",
                       target="S2a", decision="agree")
            steps.append({"step": "contract author tries to adjudicate", "result": "ACCEPTED (bug)"})
        except ReviewError as e:
            steps.append({"step": "contract author tries to adjudicate", "result": f"refused: {e}"})
        log.record(contract=contract, who="demo-reviewer-a", action="resolution", of="scenario_verdict",
                   target="S2a", decision="agree", reason="rule text says greater than or equal")
        r2 = log.to_review(contract)
        steps.append({"step": "independent adjudicator resolves", "S2a": r2["verdicts"]["S2a"],
                      "review_valid": C.validate_review(contract, r2).ok, "conflicts_kept": r2["conflicts"]})
        for who in ("demo-author", "demo-reviewer-a"):
            ind = T.assess_independence(reg, contract, h, [who])
            steps.append({"step": f"independence of {who}", "status": ind["status"], "reasons": ind["reasons"]})
        shipped = T.load()
        ind = T.assess_independence(shipped, contract, h, ["UNASSIGNED-1"])
        steps.append({"step": "shipped team.toml placeholder UNASSIGNED-1", "status": ind["status"],
                      "reasons": ind["reasons"]})
        log_lines = (Path(td) / "review.jsonl").read_text().splitlines()
    p = OUT / "reviewers" / "conflict_demo.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"note": "Demonstration with fictional demo identities in a temporary registry; "
                                     "executed by crucible.review and crucible.team.",
                             "steps": steps, "log_entries": len(log_lines)}, indent=1, sort_keys=True))
    return "reviewers/conflict_demo.json"


def security_table() -> str:
    j = OUT / "suites" / "6-security-attacks" / "junit.xml"
    rows = ["| Test | Outcome | Meaning |", "|---|---|---|"]
    for tc in ET.parse(j).getroot().iter("testcase"):
        n = tc.get("name")
        bad = any(ch.tag in ("failure", "error") for ch in tc)
        if n.endswith("_RESIDUAL"):
            meaning = "ATTACK STILL SUCCEEDS (open residual)"
        elif "control" in n or n.startswith(("test_C", "test_R0")):
            meaning = "control (honest work / attack realism)"
        else:
            meaning = "attack defended"
        rows.append(f"| `{tc.get('classname').split('.')[-1]}::{n}` | {'FAILED' if bad else 'passed'} | {meaning} |")
    p = OUT / "security" / "security_results.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# Phase B security results (Docker, FIXTURE verifier image)\n\n"
                 "A passing `_RESIDUAL` test means the attack still works. Those are open vulnerabilities.\n\n"
                 + "\n".join(rows) + "\n")
    return "security/security_results.md"


def reproducibility() -> str:
    s = json.loads((OUT / "summary.json").read_text())
    p = OUT / "REPRODUCE.md"
    p.write_text(f"""# Reproducing Phase B evidence

Environment recorded at generation: see `summary.json` -> `environment`
(Python {s['environment']['python']}, Harbor {s['environment']['harbor']}, Docker server
{s['environment']['docker_server']}, commit `{s['environment']['git_commit']}`).

No suite makes a live model call or spends API credit. The repair loop replays
`fixtures/minishop/repair/cassette.json` (hand-written SYNTHETIC answers).

```bash
uv sync
uv run python scripts/run_phase_b_suites.py          # 8 suites, raw logs + JUnit -> evidence/phase-b/suites
uv run python scripts/build_phase_b_evidence.py      # curated, redacted evidence
uv run python scripts/record_repair_cassette.py      # optional: re-record the scripted cassette (Docker)
```

Docker suites build images labelled `crucible.kind=fixture` / `crucible.fixture=1` and do not touch
other images or containers.
""")
    return "REPRODUCE.md"


def main() -> int:
    made = certificates() + repair_records() + [holdout_matrix(), reviewer_demo(), security_table(), reproducibility()]
    print("\n".join(made))
    return 0


if __name__ == "__main__":
    sys.exit(main())
