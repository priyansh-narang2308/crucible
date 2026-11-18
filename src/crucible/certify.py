"""Generation-time certification of one task.

  0. generate discovery and holdout mutants; SEAL the holdout (before any judging or repair)
  1. optional bounded repair loop on discovery survivors (crucible.repair; never sees holdout)
  2. reference / base checks, targeted wrong twins, final discovery results
  3. FREEZE hidden tests + verifier identity; score the sealed holdout exactly once
  4. gates (certification.toml) + requirement statuses -> deterministic task status

Writes a machine-readable certificate. Statuses: CERTIFIED, WEAK, NOT_CERTIFIED, NOT_RUN.
A mandatory gate that did not execute is NOT_RUN, never PASS.

Run directories are never overwritten: each run lives in `<workdir>/runs/<run_id>/`. A run
that crashed can be resumed by passing the same run_id; a completed run is refused."""
from __future__ import annotations

import datetime as _dt
import difflib
import hashlib
import json
import random
import tempfile
from pathlib import Path

from crucible import attribution as A
from crucible import contract as C
from crucible import holdout as H
from crucible import policy as PO
from crucible import residuals
from crucible import team as T
from crucible.flow import SealedSet
from crucible.mutate import added_lines, mutants
from crucible.package import make_patch
from crucible.repair import build_packet, overlay_with, repair_loop, run_discovery, survivors
from crucible.review import reviewer_ids_of


class CertifyError(RuntimeError):
    pass


def _changed_lines(ref: str, mut: str) -> list[str]:
    return [ln[1:] for ln in difflib.unified_diff(ref.splitlines(), mut.splitlines(), lineterm="", n=0)
            if ln.startswith("+") and not ln.startswith("+++")]


def _new_run_dir(workdir: Path, run_id: str | None, seed: int) -> tuple[Path, bool]:
    runs = workdir / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    if run_id is None:
        run_id = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + f"-s{seed}"
    d = runs / run_id
    if d.exists():
        if (d / "certificate.json").exists():
            raise CertifyError(f"run {run_id} is complete; refusing to overwrite it (start a new run)")
        return d, True
    d.mkdir()
    return d, False


def package_leak_scan(task_dir: Path, sealed: SealedSet) -> list[str]:
    """Agent-visible files (instruction + agent environment) must not contain sealed content."""
    hits = []
    visible = [task_dir / "instruction.md", *sorted((task_dir / "environment").rglob("*"))]
    for p in visible:
        if not p.is_file() or p.is_symlink():
            continue
        t = p.read_text(errors="replace")
        n = sum(1 for s in sealed.shingles if s in t)
        if n:
            hits.append(f"{p.relative_to(task_dir)}: {n} sealed line(s)")
    return hits


def _identity(judge) -> dict:
    return {"verifier_image_id": getattr(judge, "image_id", "unknown"),
            "judge_kind": getattr(judge, "kind", type(judge).__name__)}


def certify(*, task_dir: Path, contract: dict, review: dict, repo: Path, reference_overlay: Path,
            twins: dict[str, tuple[str, Path, bool]], mutation_files: list[str], judge, workdir: Path,
            seed: int = 0, adjudication: dict[str, str] | None = None, min_twins: int = 2,
            controls: dict[str, tuple[str, Path]] | None = None, run_id: str | None = None,
            label: str | None = None, policy: PO.Policy | None = None, registry: T.Registry | None = None,
            authorship_file: Path | None = None, repair: dict | None = None,
            harbor_evidence: dict | None = None,
            _tamper_after_freeze=None) -> dict:
    """`repo` is the base tree the agent starts from; pass the package's own snapshot
    (`task_dir/environment/repo`) so patches match the image byte for byte.

    `repair` = {"llm": Provider, "rebuild": fn(contract, iteration, attempt) -> (task_dir, judge),
                "author_id": team.toml identity of the repairer (default model:<model>)}
    enables the bounded repair loop (max iterations from certification.toml). Without it the
    repair gate reports NOT_RUN and the repair packet is still written for inspection."""
    adjudication = adjudication or {}
    pol = policy or PO.load()
    reg = registry or T.load()
    run, resumed = _new_run_dir(Path(workdir), run_id, seed)
    ledger = H.HoldoutLedger(run / "holdout_ledger.jsonl")
    prov_p = task_dir / "evidence" / "provenance.json"
    cert: dict = {"label": label or ("FIXTURE" if "fixtures" in str(repo) or "fixture" in task_dir.name else "REPO"),
                  "run_id": run.name, "resumed": resumed, "schema": "crucible-certificate/2",
                  "contract_sha256_input": C.sha256_of(contract), "seed": seed,
                  "policy": {"path": pol.path, "sha256": pol.sha256},
                  "team_registry_sha256": reg.sha256,
                  "provenance": json.loads(prov_p.read_text()) if prov_p.exists() else None}
    gates: list[PO.Gate] = [PO.policy_review_gate(pol, reg)]

    # 0. generate and SEAL the holdout before any judging or repair
    hold_dir = run / "holdout"
    rng = random.Random(seed)
    gen = {"discovery": [], "holdout": []}
    ref_text: dict[str, str] = {}
    for rel in mutation_files:
        old = (repo / rel).read_text() if (repo / rel).exists() else ""
        new = (reference_overlay / rel).read_text()
        ref_text[rel] = new
        lines = added_lines(old, new)
        for kind, ops in (("discovery", H.DISCOVERY_OPERATORS), ("holdout", H.HOLDOUT_OPERATORS)):
            for m in mutants(new, lines, set(ops), f"{kind[0]}-{Path(rel).stem}"):
                gen[kind].append((rel, m))
    if not any(e["event"] == "seal" for e in ledger.events()):
        if hold_dir.exists():
            raise CertifyError(f"{hold_dir} exists without a seal event; refusing to reuse it")
        hold_dir.mkdir()
        rng.shuffle(gen["holdout"])
        for rel, m in gen["holdout"]:
            (hold_dir / f"{m.mutant_id}.json").write_text(json.dumps(
                {"file": rel, "operator": m.operator, "line": m.line, "description": m.description,
                 "source": m.source, "changed_lines": _changed_lines(ref_text[rel], m.source)}))
        seal = ledger.seal(hold_dir, {"generator": "crucible.mutate/2", "operators": sorted(H.HOLDOUT_OPERATORS),
                                      "discovery_operators": sorted(H.DISCOVERY_OPERATORS),
                                      "seed": seed, "files": mutation_files})
    else:
        seal = json.loads((hold_dir / "MANIFEST.json").read_text())
    cert["holdout_seal"] = {**seal["meta"], "n_items": len(seal["files"])}
    # Sealed fingerprint = the lines that make each holdout item distinct (not the shared
    # reference context, which the repairer legitimately knows).
    sealed_lines = []
    for name in seal["files"]:
        sealed_lines += json.loads((hold_dir / name).read_text())["changed_lines"]
    sealed = SealedSet.from_texts([hold_dir], sealed_lines)

    with tempfile.TemporaryDirectory() as tds:
        td = Path(tds)
        # 1. bounded repair loop (discovery only; holdout already sealed)
        if repair:
            rl = repair_loop(llm=repair["llm"], contract=contract, task_dir=task_dir, judge=judge, repo=repo,
                             reference_overlay=reference_overlay, discovery_items=gen["discovery"],
                             ref_text=ref_text, sealed=sealed, adjudication=adjudication,
                             max_iterations=int(pol["repair"]["max_iterations"]), log_dir=run / "repair",
                             td=td, rebuild=repair["rebuild"])
            for it in rl["iterations"]:
                ledger._append({"event": "repair_iteration", "iteration": it["iteration"],
                                "prompt_sha256": it.get("prompt_sha256"), "output_sha256": it.get("output_sha256"),
                                "decision": it.get("decision")})
            contract, task_dir, judge, disc = rl["contract"], rl["task_dir"], rl["judge"], rl["discovery"]
            cert["repair"] = {"executed": True, "decision": rl["decision"], "max_iterations": rl["max_iterations"],
                              "author_id": repair.get("author_id") or f"model:{repair['llm'].model}",
                              "iterations": rl["iterations"], "provider": type(repair["llm"]).__name__,
                              "live_model_calls": bool(getattr(repair["llm"], "live", False))}
        else:
            disc = run_discovery(judge, repo, reference_overlay, gen["discovery"], ref_text, td, adjudication)
            cert["repair"] = {"executed": False, "reason": "no repair provider supplied"}
        # the packet for the CURRENT survivors (after any repair), for inspection
        packet, inc, withheld = build_packet(contract, survivors(disc), sealed)
        (run / "repair_packet.md").write_text(packet)
        cert["repair_packet"] = {"path": "repair_packet.md", "n_survivors": len(inc),
                                 "withheld_by_flow_policy": withheld,
                                 "sha256": hashlib.sha256(packet.encode()).hexdigest()}
        cert["contract_sha256"] = C.sha256_of(contract)
        cert["contract_changed_by_repair"] = cert["contract_sha256"] != cert["contract_sha256_input"]
        identity = _identity(judge)
        cert["verifier_identity"] = identity
        scoring_paths = [task_dir / "tests"]

        # 2. reference must pass; base must fail; targeted twins
        ref_r, ref_d = judge(make_patch(repo, reference_overlay))
        base_r, base_d = judge(None)
        cert["reference"], cert["base"] = ref_r, base_r
        cert["regression_observation"] = {k: ref_d.get("regression", {}).get(k) for k in
                                          ("mode", "trust_level", "trust", "tamper", "error")}
        gates.append(PO.Gate("reference_passes", PO.PASS if ref_r.get("reward") == 1 else PO.FAIL,
                             [] if ref_r.get("reward") == 1 else ["reference does not earn reward 1"]))
        gates.append(PO.Gate("base_fails", PO.PASS if base_r.get("reward") == 0 else PO.FAIL,
                             [] if base_r.get("reward") == 0 else ["unmodified base already earns reward"]))
        gates.append(PO.regression_trust_gate(ref_d, pol))
        tw = []
        for tid, (target, path, reviewed) in twins.items():
            r, d = judge(make_patch(repo, path))
            tw.append(A.classify(tid, target, r, d, reviewed=reviewed))
        cert["twins"] = [t.to_dict() for t in tw]
        cert["controls"] = []   # classifier controls: reported, never counted toward any requirement
        for cid, (target, path) in (controls or {}).items():
            r, d = judge(make_patch(repo, path))
            cert["controls"].append(A.classify(cid, target, r, d).to_dict())
        for x in disc:
            x.pop("_diff", None)
        cert["discovery"] = {"results": disc, "counts": H.denominators(disc)}
        leaks = package_leak_scan(task_dir, sealed)
        cert["package_leak_scan"] = leaks
        gates.append(PO.Gate("package_leak_scan", PO.FAIL if leaks else PO.PASS,
                             [f"agent-visible package leaks sealed content: {h}" for h in leaks]))

        # 3. freeze (every file under tests/ + verifier identity), then score holdout once
        if not any(e["event"] == "freeze" for e in ledger.events()):
            cert["tests_sha256"] = ledger.freeze_tests(scoring_paths, root=task_dir, identity=identity)
        else:
            cert["tests_sha256"] = [e for e in ledger.events() if e["event"] == "freeze"][-1]["tests_sha256"]
        if _tamper_after_freeze:            # test hook: simulates a post-freeze modification
            identity = _tamper_after_freeze(task_dir, identity) or identity

        def score_one(name: str, path: Path) -> dict:
            m = json.loads(path.read_text())
            r, d = judge(make_patch(repo, overlay_with(reference_overlay, m["file"], m["source"], td)))
            res = A.classify_untargeted(name[:-5], r, d)
            res.update(operator=m["operator"], line=m["line"], description=m["description"])
            return res
        hres = None
        try:
            hres = ledger.score(hold_dir, scoring_paths, score_one, root=task_dir, identity=identity)
            gates.append(PO.Gate("holdout_integrity", PO.PASS))
        except H.HoldoutViolation as e:
            gates.append(PO.Gate("holdout_integrity", PO.FAIL, [f"holdout integrity violated: {e}"]))
        if hres is not None:
            for x in hres:
                x["adjudication"] = adjudication.get(x["mutant_id"])
            cert["holdout"] = {"results": hres, "counts": H.denominators(hres),
                               "note": "finite-input kill/survive only; no equivalence claim is made"}
        else:
            cert["holdout"] = {"results": None, "counts": None, "note": "not scored (integrity violation)"}
        hg = PO.holdout_gate(hres, pol, executed=hres is not None)
        gates.append(hg)

    # 4. review independence (computed), requirement statuses, decision
    rv = C.validate_review(contract, review)
    derived = None
    if cert["contract_changed_by_repair"]:
        derived = (cert["contract_sha256_input"], [cert["repair"]["author_id"]])
    ind = T.assess_independence(reg, contract, C.sha256_of(contract), reviewer_ids_of(review), authorship_file,
                                derived_from=derived)
    if derived is not None and ind["authors"] is not None:
        # lineage record so later reviews/adjudications of the repaired contract see the same
        # author set (`crucible review --authorship <run>/authorship.json`)
        (run / "authorship.json").write_text(json.dumps(
            {"contract_sha256": C.sha256_of(contract), "authors": ind["authors"],
             "derived_from": {"contract_sha256": derived[0], "added_authors": derived[1]}}, indent=1))
    unresolved_conf = [c for c in review.get("conflicts", []) if not c.get("resolved")]
    cert["review"] = {"ok": rv.ok, "errors": rv.errors, "independent": ind["independent"],
                      "independence": ind, "conflicts": review.get("conflicts", []),
                      "unresolved_conflicts": len(unresolved_conf)}
    gates.append(PO.Gate("review_independence", ind["status"], ind["reasons"],
                         {"reviewers": ind["reviewers"], "eligible": ind["eligible"], "authors": ind["authors"]}))
    min_h = int(pol["holdout"]["min_attributed_per_requirement"])
    h_scored = hres is not None and hg.status != PO.NOT_RUN
    statuses = {}
    for q in contract["requirements"]:
        h_att = sum(1 for x in (hres or []) if x.get("req") == q["id"])
        s = A.requirement_status(q["id"], contract, ref_d, base_d, tw, adjudication, rv.ok,
                                 min_twins=min_twins, review_independent=ind["independent"],
                                 holdout_attributed=h_att if h_scored else None, min_holdout_attributed=min_h)
        statuses[q["id"]] = {"status": s.status, "reasons": s.reasons, "twin_counts": s.counts,
                             "mandatory": q.get("mandatory", True),
                             "discovery_attributed": sum(1 for x in disc if x["req"] == q["id"]),
                             "holdout_attributed": h_att if hres is not None else None}
    cert["requirements"] = statuses
    # Phase C: Harbor gates. Without Harbor evidence they are absent, hence NOT_RUN in decide().
    if harbor_evidence is not None:
        from crucible.harborx import gates as HG
        hg_list = HG.all_gates(harbor_evidence)
        gates += hg_list
        cert["harbor"] = {"harbor_version": harbor_evidence.get("harbor_version"),
                          "commands": harbor_evidence.get("commands"),
                          "jobs": {k: {"job_id": (harbor_evidence.get(k) or {}).get("job_id"),
                                       "job_dir": (harbor_evidence.get(k) or {}).get("job_dir")}
                                   for k in ("oracle", "nop", "oracle_repeat", "nop_repeat", "regrade")
                                   if harbor_evidence.get(k)}}
    else:
        cert["harbor"] = None
    cert["gates"] = [g.to_dict() for g in gates]
    ts, why = PO.decide(gates, {k: v["status"] for k, v in statuses.items()}, contract, pol)
    cert["task_status"] = {"status": ts, "blockers": why, "reasons": why,
                           "rule": "certification.toml [decision]: FAIL/NOT_CERTIFIED > NOT_RUN > WEAK > CERTIFIED"}
    cert["residuals"] = residuals.for_certificate()
    cert["ledger"] = ledger.events()
    cert["run_dir"] = str(run)
    (run / "certificate.json").write_text(json.dumps(cert, indent=1, sort_keys=True))
    return cert
