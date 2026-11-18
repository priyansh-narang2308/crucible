"""Generation pipeline (Tier 1): profile -> contract -> private scenarios -> reference ->
twins. Each stage is a flow-gated role call; each output is validated before the next stage.
Produces the inputs for `crucible package` and `crucible certify`; it does not certify, and
generated twins are unreviewed (so never witnesses) until a human records a twin review.

Stage failures are recorded and stop the pipeline (intention-to-treat: an attempt without a
package is still an attempt, and its cost is in the ledger)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import yaml

from crucible import profile as P
from crucible import repo as R
from crucible import roles
from crucible.llm import Provider
from crucible.package import make_patch


def _source_pack(root: Path, prof: P.Profile, max_chars: int = 60_000) -> str:
    parts, n = [], 0
    for m in prof.important_modules:
        t = (root / m["path"]).read_text(errors="replace")
        block = f"### {m['path']}\n```python\n{t}\n```\n"
        if n + len(block) > max_chars:
            break
        parts.append(block)
        n += len(block)
    return "\n".join(parts)


def generate(llm: Provider, *, repo: Path, seed: str, workdir: Path) -> dict:
    workdir.mkdir(parents=True, exist_ok=True)
    stages: dict = {}
    with tempfile.TemporaryDirectory() as td:
        snap_dir = Path(td) / "repo"
        snap = R.snapshot(repo, snap_dir)
        prof = P.profile_static(snap_dir)
        stages["snapshot"] = {"commit": snap.commit, "tree_sha256": snap.tree_sha256}
        try:
            contract = roles.author_contract(llm, {k: v for k, v in prof.to_dict().items() if k != "root"},
                                             seed, snap_dir)
            stages["contract"] = "ok"
            contract = roles.add_private_scenarios(llm, contract)
            stages["private_scenarios"] = "ok"
            (workdir / "contract.yaml").write_text(yaml.safe_dump(contract, sort_keys=False))
            from crucible import contract as C
            (workdir / "authorship.json").write_text(json.dumps({
                "contract_sha256": C.sha256_of(contract),
                "authors": [f"model:{llm.model}"],
                "roles": {"contract_author": f"model:{llm.model}", "test_author": f"model:{llm.model}"},
                "provider": type(llm).__name__, "live": bool(getattr(llm, "live", False))}, indent=1))
            ref, dels = roles.implement_reference(llm, contract, _source_pack(snap_dir, prof), workdir / "reference")
            stages["reference"] = {"files": sorted(p.relative_to(ref).as_posix() for p in ref.rglob("*") if p.is_file()),
                                   "deletions": list(dels)}
            patch = make_patch(snap_dir, ref, deletions=dels)
            twins = roles.generate_twins(llm, contract, patch, workdir / "twins")
            (workdir / "twins.yaml").write_text(yaml.safe_dump({"twins": {
                k: {"target": t, "path": f"twins/{k}", "reviewed": False} for k, (t, _, _) in twins.items()}}))
            stages["twins"] = sorted(twins)
            status = "generated"
        except (roles.RoleOutputError, ValueError) as e:
            status = "failed"
            stages["error"] = f"{type(e).__name__}: {e}"
    res = {"status": status, "stages": stages, "cost": llm.ledger.summary(),
           "next": "record twin reviews, then `crucible package` and `crucible certify`" if status == "generated" else None}
    (workdir / "generation.json").write_text(json.dumps(res, indent=1, sort_keys=True))
    return res
