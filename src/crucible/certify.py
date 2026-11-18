"""Generation-time certification of one task: reference/base checks, targeted wrong twins,
discovery mutants, then a sealed holdout scored once against the frozen verifier.
Writes a machine-readable certificate. No LLM calls; no repair happens here (survivors are
packaged for the repair loop through crucible.flow, which never sees the holdout).

Run directories are never overwritten: each run lives in `<workdir>/runs/<run_id>/`. A run
that crashed can be resumed by passing the same run_id; a completed run is refused."""
from __future__ import annotations

import datetime as _dt
import difflib
import hashlib
import json
import random
import shutil
import tempfile
from pathlib import Path

from crucible import attribution as A
from crucible import contract as C
from crucible import holdout as H
from crucible import residuals
from crucible.flow import Artifact, FlowViolation, SealedSet, assemble
from crucible.mutate import added_lines, mutants
from crucible.package import make_patch

REPAIR_TEMPLATE = """You are repairing hidden scenario tests for the contract below. These wrong
implementations were NOT rejected by the current tests. Add or strengthen scenarios so that
each is rejected, without rejecting any implementation the contract allows.

## Contract
{contract}

## Surviving wrong implementations (diff against the reference)
{survivors}
"""


class CertifyError(RuntimeError):
    pass


def _overlay_with(reference_overlay: Path, rel: str, text: str, td: Path) -> Path:
    d = td / hashlib.sha1((rel + "\0" + text).encode()).hexdigest()[:12]
    if not d.exists():
        shutil.copytree(reference_overlay, d)
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text)
    return d


def _changed_lines(ref: str, mut: str) -> list[str]:
    return [ln[1:] for ln in difflib.unified_diff(ref.splitlines(), mut.splitlines(), lineterm="", n=0)
            if ln.startswith("+") and not ln.startswith("+++")]


def _diff(ref: str, mut: str, rel: str) -> str:
    return "\n".join(difflib.unified_diff(ref.splitlines(), mut.splitlines(), f"a/{rel}", f"b/{rel}",
                                          lineterm="", n=1))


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


def certify(*, task_dir: Path, contract: dict, review: dict, repo: Path, reference_overlay: Path,
            twins: dict[str, tuple[str, Path, bool]], mutation_files: list[str], judge, workdir: Path,
            seed: int = 0, adjudication: dict[str, str] | None = None, min_twins: int = 2,
            controls: dict[str, tuple[str, Path]] | None = None, run_id: str | None = None,
            label: str | None = None) -> dict:
    """`repo` is the base tree the agent starts from; pass the package's own snapshot
    (`task_dir/environment/repo`) so patches match the image byte for byte."""
    adjudication = adjudication or {}
    run, resumed = _new_run_dir(Path(workdir), run_id, seed)
    ledger = H.HoldoutLedger(run / "holdout_ledger.jsonl")
    scoring_paths = [task_dir / "tests"]
    identity = {"verifier_image_id": getattr(judge, "image_id", "unknown"),
                "judge_kind": getattr(judge, "kind", type(judge).__name__)}
    prov_p = task_dir / "evidence" / "provenance.json"
    cert: dict = {"label": label or ("FIXTURE" if "fixtures" in str(repo) or "fixture" in task_dir.name else "REPO"),
                  "run_id": run.name, "resumed": resumed,
                  "contract_sha256": C.sha256_of(contract), "seed": seed, "verifier_identity": identity,
                  "provenance": json.loads(prov_p.read_text()) if prov_p.exists() else None}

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
    cert["holdout_seal"] = seal["meta"]
    # Sealed fingerprint = the lines that make each holdout item distinct (not the shared
    # reference context, which the repairer legitimately knows).
    sealed_lines = []
    for name in seal["files"]:
        sealed_lines += json.loads((hold_dir / name).read_text())["changed_lines"]
    sealed = SealedSet.from_texts([hold_dir], sealed_lines)

    with tempfile.TemporaryDirectory() as tds:
        td = Path(tds)
        # 1. reference must pass; base must fail at least one scenario per requirement
        ref_r, ref_d = judge(make_patch(repo, reference_overlay))
        base_r, base_d = judge(None)
        cert["reference"] = ref_r
        cert["base"] = base_r

        # 2. targeted wrong twins
        tw = []
        for tid, (target, path, reviewed) in twins.items():
            r, d = judge(make_patch(repo, path))
            tw.append(A.classify(tid, target, r, d, reviewed=reviewed))
        cert["twins"] = [t.to_dict() for t in tw]
        # classifier controls: reported, never counted toward any requirement's status
        cert["controls"] = []
        for cid, (target, path) in (controls or {}).items():
            r, d = judge(make_patch(repo, path))
            cert["controls"].append(A.classify(cid, target, r, d).to_dict())

        # 3. discovery mutants (repair loop input; never holdout)
        disc = []
        for rel, m in gen["discovery"]:
            r, d = judge(make_patch(repo, _overlay_with(reference_overlay, rel, m.source, td)))
            res = A.classify_untargeted(m.mutant_id, r, d)
            res.update(operator=m.operator, line=m.line, description=m.description,
                       adjudication=adjudication.get(m.mutant_id), file=rel)
            res["_diff"] = _diff(ref_text[rel], m.source, rel)
            disc.append(res)

        # 3b. repair packet through the information-flow policy (never contains holdout content)
        survivors, withheld = [], []
        for x in disc:
            if x["classification"] != "survived" or x.get("adjudication") == "permitted":
                continue
            a = Artifact("discovery_survivor", "s", x["_diff"])
            try:
                assemble("test_repairer", [a], "{s}", sealed)
                survivors.append(f"### {x['mutant_id']} ({x['operator']}, line {x['line']})\n{x['_diff']}")
            except FlowViolation as e:
                withheld.append({"mutant_id": x["mutant_id"], "reason": str(e)})
        packet = assemble("test_repairer",
                          [Artifact("contract", "contract", json.dumps(contract, indent=1, sort_keys=True)),
                           Artifact("discovery_survivor", "survivors", "\n\n".join(survivors) or "(none)")],
                          REPAIR_TEMPLATE, sealed)
        (run / "repair_packet.md").write_text(packet)
        for x in disc:
            x.pop("_diff", None)
        cert["discovery"] = {"results": disc, "counts": H.denominators(disc)}
        cert["repair_packet"] = {"path": "repair_packet.md", "n_survivors": len(survivors),
                                 "withheld_by_flow_policy": withheld,
                                 "sha256": hashlib.sha256(packet.encode()).hexdigest()}
        cert["package_leak_scan"] = package_leak_scan(task_dir, sealed)

        # 4. freeze (every file under tests/ + verifier identity), then score holdout once
        if not any(e["event"] == "freeze" for e in ledger.events()):
            cert["tests_sha256"] = ledger.freeze_tests(scoring_paths, root=task_dir, identity=identity)
        else:
            cert["tests_sha256"] = [e for e in ledger.events() if e["event"] == "freeze"][-1]["tests_sha256"]

        def score_one(name: str, path: Path) -> dict:
            m = json.loads(path.read_text())
            r, d = judge(make_patch(repo, _overlay_with(reference_overlay, m["file"], m["source"], td)))
            res = A.classify_untargeted(name[:-5], r, d)
            res.update(operator=m["operator"], line=m["line"], description=m["description"])
            return res
        hres = ledger.score(hold_dir, scoring_paths, score_one, root=task_dir, identity=identity)
        for x in hres:
            x["adjudication"] = adjudication.get(x["mutant_id"])
        cert["holdout"] = {"results": hres, "counts": H.denominators(hres),
                           "note": "finite-input kill/survive only; no equivalence claim is made"}

    rv = C.validate_review(contract, review)
    independent = bool(review.get("reviewer", {}).get("independent", False))
    cert["review"] = {"ok": rv.ok, "errors": rv.errors, "independent": independent}
    statuses = {}
    for q in contract["requirements"]:
        s = A.requirement_status(q["id"], contract, ref_d, base_d, tw, adjudication, rv.ok,
                                 min_twins=min_twins, review_independent=independent)
        statuses[q["id"]] = {"status": s.status, "reasons": s.reasons, "twin_counts": s.counts,
                             "mandatory": q.get("mandatory", True),
                             "discovery_attributed": sum(1 for x in disc if x["req"] == q["id"]),
                             "holdout_attributed": sum(1 for x in hres if x["req"] == q["id"])}
    cert["requirements"] = statuses
    blockers = [f"agent-visible package leaks sealed content: {h}" for h in cert["package_leak_scan"]]
    ts, why = A.task_status({k: v["status"] for k, v in statuses.items()}, contract,
                            reference_reward=ref_r.get("reward", 0), base_reward=base_r.get("reward", 1),
                            task_blockers=blockers)
    cert["task_status"] = {"status": ts, "reasons": why,
                           "rule": "CERTIFIED only if every mandatory requirement is CERTIFIED; "
                                   "any REJECTED or task blocker -> NOT_CERTIFIED; else any WEAK -> WEAK"}
    cert["residuals"] = residuals.for_certificate()
    cert["ledger"] = ledger.events()
    cert["run_dir"] = str(run)
    (run / "certificate.json").write_text(json.dumps(cert, indent=1, sort_keys=True))
    return cert
