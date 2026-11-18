"""Generation-time certification of one task: reference/base checks, targeted wrong twins,
discovery mutants, then a sealed holdout scored once against the frozen hidden suite.
Writes a machine-readable certificate. No LLM calls; no repair happens here (survivors are
reported for adjudication or for the repair loop, which never sees the holdout)."""
from __future__ import annotations

import hashlib
import json
import random
import shutil
import tempfile
from pathlib import Path

from crucible import attribution as A
from crucible import contract as C
from crucible import holdout as H
from crucible.mutate import added_lines, mutants
from crucible.package import make_patch


def _overlay_with(reference_overlay: Path, rel: str, text: str, td: Path) -> Path:
    d = td / hashlib.sha1(text.encode()).hexdigest()[:12]
    shutil.copytree(reference_overlay, d)
    (d / rel).write_text(text)
    return d


def certify(*, task_dir: Path, contract: dict, review: dict, repo: Path, reference_overlay: Path,
            twins: dict[str, tuple[str, Path, bool]], mutation_files: list[str], judge, workdir: Path,
            seed: int = 0, adjudication: dict[str, str] | None = None, min_twins: int = 2,
            controls: dict[str, tuple[str, Path]] | None = None) -> dict:
    adjudication = adjudication or {}
    workdir.mkdir(parents=True, exist_ok=True)
    ledger = H.HoldoutLedger(workdir / "holdout_ledger.jsonl")
    if ledger.path.exists():
        ledger.path.unlink()
    hidden = [task_dir / "tests" / "hidden" / "scenarios.json", task_dir / "tests" / "hidden" / "expected.json",
              task_dir / "tests" / "crucible" / "regression_ids.json"]
    cert: dict = {"label": "FIXTURE" if "fixtures" in str(repo) else "REPO",
                  "contract_sha256": C.sha256_of(contract), "seed": seed}

    # 0. generate and SEAL the holdout before any judging or repair
    hold_dir = workdir / "holdout"
    if hold_dir.exists():
        shutil.rmtree(hold_dir)
    hold_dir.mkdir()
    rng = random.Random(seed)
    gen = {"discovery": [], "holdout": []}
    for rel in mutation_files:
        old = (repo / rel).read_text() if (repo / rel).exists() else ""
        new = (reference_overlay / rel).read_text()
        lines = added_lines(old, new)
        for kind, ops in (("discovery", H.DISCOVERY_OPERATORS), ("holdout", H.HOLDOUT_OPERATORS)):
            for m in mutants(new, lines, set(ops), f"{kind[0]}-{Path(rel).stem}"):
                gen[kind].append((rel, m))
    rng.shuffle(gen["holdout"])
    for rel, m in gen["holdout"]:
        (hold_dir / f"{m.mutant_id}.json").write_text(json.dumps(
            {"file": rel, "operator": m.operator, "line": m.line, "description": m.description, "source": m.source}))
    cert["holdout_seal"] = ledger.seal(hold_dir, {"generator": "crucible.mutate/1",
                                                  "operators": sorted(H.HOLDOUT_OPERATORS),
                                                  "discovery_operators": sorted(H.DISCOVERY_OPERATORS),
                                                  "seed": seed, "files": mutation_files})["meta"]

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
                       adjudication=adjudication.get(m.mutant_id))
            disc.append(res)
        cert["discovery"] = {"results": disc, "counts": H.denominators(disc)}

        # 4. freeze, then score holdout exactly once
        cert["tests_sha256"] = ledger.freeze_tests(hidden)
        manifest = ledger.authorize_scoring(hold_dir, hidden)
        hres = []
        for name in sorted(manifest["files"]):
            m = json.loads((hold_dir / name).read_text())
            mid = name[:-5]
            r, d = judge(make_patch(repo, _overlay_with(reference_overlay, m["file"], m["source"], td)))
            res = A.classify_untargeted(mid, r, d)
            res.update(operator=m["operator"], line=m["line"], description=m["description"],
                       adjudication=adjudication.get(mid))
            hres.append(res)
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
                             "discovery_attributed": sum(1 for x in disc if x["req"] == q["id"]),
                             "holdout_attributed": sum(1 for x in hres if x["req"] == q["id"])}
    cert["requirements"] = statuses
    cert["ledger"] = ledger.events()
    (workdir / "certificate.json").write_text(json.dumps(cert, indent=1, sort_keys=True))
    return cert
