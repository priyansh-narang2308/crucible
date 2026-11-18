"""Discovery / holdout separation.

Lifecycle (enforced by `HoldoutLedger`):
  1. seal(holdout_dir, meta)       -> manifest of sha256 per file + generator metadata
  2. freeze_tests(paths)           -> sha256 of the hidden suite; repair is now closed
  3. score(...)                    -> allowed only if sealed earlier, tests frozen, hashes unchanged
Repair prompts are built through crucible.flow, which refuses anything under a sealed dir.
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path

DISCOVERY_OPERATORS = frozenset({"relop_swap", "const_perturb", "bool_negate", "return_none"})
HOLDOUT_OPERATORS = frozenset({"arith_swap", "raise_to_pass", "membership_invert"})


class HoldoutViolation(RuntimeError):
    pass


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tree_hashes(d: Path) -> dict[str, str]:
    return {p.relative_to(d).as_posix(): sha256_file(p) for p in sorted(d.rglob("*")) if p.is_file()}


def check_operator_disjointness(discovery: set[str], holdout: set[str]) -> None:
    both = set(discovery) & set(holdout)
    if both:
        raise HoldoutViolation(f"discovery and holdout share operators: {sorted(both)}")


@dataclass
class HoldoutLedger:
    path: Path  # append-only JSONL

    def _append(self, rec: dict) -> None:
        rec = {"t": time.time(), **rec}
        with self.path.open("a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")

    def events(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(x) for x in self.path.read_text().splitlines() if x.strip()]

    def seal(self, holdout_dir: Path, meta: dict) -> dict:
        if any(e["event"] == "freeze" for e in self.events()):
            raise HoldoutViolation("holdout must be sealed BEFORE tests are frozen/repaired")
        need = {"generator", "operators", "seed"}
        if not need <= set(meta):
            raise HoldoutViolation(f"holdout metadata must include {sorted(need)}")
        check_operator_disjointness(set(meta.get("discovery_operators", DISCOVERY_OPERATORS)),
                                    set(meta["operators"]))
        manifest = {"dir": str(holdout_dir), "files": tree_hashes(holdout_dir), "meta": meta}
        (holdout_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
        self._append({"event": "seal", "manifest_sha256": hashlib.sha256(
            json.dumps(manifest, sort_keys=True).encode()).hexdigest(), "n_files": len(manifest["files"])})
        return manifest

    def freeze_tests(self, files: list[Path]) -> str:
        h = hashlib.sha256()
        for f in sorted(files):
            h.update(f.name.encode() + b"\0" + f.read_bytes())
        digest = h.hexdigest()
        self._append({"event": "freeze", "tests_sha256": digest})
        return digest

    def authorize_scoring(self, holdout_dir: Path, test_files: list[Path]) -> dict:
        ev = self.events()
        seals = [e for e in ev if e["event"] == "seal"]
        freezes = [e for e in ev if e["event"] == "freeze"]
        if not seals:
            raise HoldoutViolation("holdout was never sealed")
        if not freezes:
            raise HoldoutViolation("tests were never frozen")
        if seals[-1]["t"] > freezes[-1]["t"]:
            raise HoldoutViolation("holdout sealed after the freeze")
        if any(e["event"] == "score" for e in ev):
            raise HoldoutViolation("holdout already scored once; rescoring after changes is not allowed")
        manifest = json.loads((holdout_dir / "MANIFEST.json").read_text())
        if hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest() != seals[-1]["manifest_sha256"]:
            raise HoldoutViolation("MANIFEST.json does not match the sealed manifest hash")
        now = {k: v for k, v in tree_hashes(holdout_dir).items() if k != "MANIFEST.json"}
        if now != manifest["files"]:
            raise HoldoutViolation("holdout files changed since sealing")
        h = hashlib.sha256()
        for f in sorted(test_files):
            h.update(f.name.encode() + b"\0" + f.read_bytes())
        if h.hexdigest() != freezes[-1]["tests_sha256"]:
            raise HoldoutViolation("hidden tests changed after the freeze")
        self._append({"event": "score", "tests_sha256": freezes[-1]["tests_sha256"]})
        return manifest


def denominators(results: list[dict]) -> dict:
    """results: [{'classification': ..., 'adjudication': 'true_miss'|'permitted'|None}]"""
    gen = len(results)
    inv = sum(r["classification"] == "invalid" for r in results)
    surv = [r for r in results if r["classification"] == "survived"]
    out = {
        "generated": gen,
        "invalid": inv,
        "valid": gen - inv,
        "killed_attributed": sum(r["classification"] == "attributed" for r in results),
        "killed_collateral": sum(r["classification"] == "collateral" for r in results),
        "misattributed": sum(r["classification"] == "misattributed" for r in results),
        "survived_true_miss": sum(r.get("adjudication") == "true_miss" for r in surv),
        "survived_permitted": sum(r.get("adjudication") == "permitted" for r in surv),
        "unresolved": sum(r.get("adjudication") not in ("true_miss", "permitted") for r in surv),
    }
    out["killed_any"] = out["killed_attributed"] + out["killed_collateral"] + out["misattributed"]
    denom = out["valid"] - out["unresolved"] - out["survived_permitted"]
    out["adequacy_attributed"] = f"{out['killed_attributed']}/{denom}" if denom else "n/a"
    out["unresolved_share"] = f"{out['unresolved']}/{out['valid']}" if out["valid"] else "n/a"
    return out
