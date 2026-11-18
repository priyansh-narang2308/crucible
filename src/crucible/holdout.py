"""Discovery / holdout separation.

Lifecycle (enforced by `HoldoutLedger`):
  1. seal(holdout_dir, meta)       -> manifest of sha256 per file + generator metadata
  2. freeze_tests(paths, root, identity) -> sha256 over every scoring-relevant file (relative
                                     path + content) and the verifier identity; repair is closed
  3. score(...)                    -> allowed only if sealed earlier, tests frozen, hashes unchanged;
                                     events score_started / score_item / score_completed;
                                     resumable after a crash, idempotent once completed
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

    @staticmethod
    def scoring_digest(paths: list[Path], root: Path, identity: dict | None = None) -> tuple[str, dict]:
        """sha256 over every file under `paths` (files or directories), keyed by its path
        RELATIVE to `root` (so two files with the same name cannot collide and a moved file is
        a change), plus `identity` (verifier image id, judge version, ...)."""
        root = Path(root).resolve()
        files: dict[str, str] = {}
        for p in paths:
            p = Path(p).resolve()
            if root != p and root not in p.parents:
                raise HoldoutViolation(f"{p} is outside the scoring root {root}")
            items = [x for x in sorted(p.rglob("*")) if x.is_file()] if p.is_dir() else [p]
            if not items:
                raise HoldoutViolation(f"nothing to hash under {p}")
            for f in items:
                files[f.relative_to(root).as_posix()] = sha256_file(f)
        h = hashlib.sha256()
        for rel in sorted(files):
            h.update(rel.encode() + b"\0" + files[rel].encode() + b"\n")
        h.update(b"identity\0" + json.dumps(identity or {}, sort_keys=True).encode())
        return h.hexdigest(), files

    def freeze_tests(self, files: list[Path], root: Path | None = None, identity: dict | None = None) -> str:
        root = root if root is not None else Path(_common_root(files))
        digest, table = self.scoring_digest(files, root, identity)
        self._append({"event": "freeze", "tests_sha256": digest, "n_files": len(table),
                      "identity": identity or {}})
        return digest

    def authorize_scoring(self, holdout_dir: Path, test_files: list[Path], root: Path | None = None,
                          identity: dict | None = None, *, resume: bool = False) -> dict:
        ev = self.events()
        seals = [e for e in ev if e["event"] == "seal"]
        freezes = [e for e in ev if e["event"] == "freeze"]
        if not seals:
            raise HoldoutViolation("holdout was never sealed")
        if not freezes:
            raise HoldoutViolation("tests were never frozen")
        if seals[-1]["t"] > freezes[-1]["t"] or len(seals) > 1:
            raise HoldoutViolation("holdout sealed after the freeze, or sealed more than once")
        if any(e["event"] == "repair_iteration" and e["t"] > freezes[-1]["t"] for e in ev):
            raise HoldoutViolation("a repair iteration was recorded after the tests were frozen")
        if any(e["event"] == "repair_iteration" and e["t"] < seals[-1]["t"] for e in ev):
            raise HoldoutViolation("repair ran before the holdout was sealed")
        started = [e for e in ev if e["event"] in ("score", "score_started")]
        if started and not resume:
            raise HoldoutViolation("holdout already scored once; rescoring after changes is not allowed")
        manifest = json.loads((holdout_dir / "MANIFEST.json").read_text())
        if hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest() != seals[-1]["manifest_sha256"]:
            raise HoldoutViolation("MANIFEST.json does not match the sealed manifest hash")
        now = {k: v for k, v in tree_hashes(holdout_dir).items() if k != "MANIFEST.json"}
        if now != manifest["files"]:
            raise HoldoutViolation("holdout files changed since sealing")
        root = root if root is not None else Path(_common_root(test_files))
        digest, _ = self.scoring_digest(test_files, root, identity)
        if digest != freezes[-1]["tests_sha256"]:
            raise HoldoutViolation("hidden tests or verifier identity changed after the freeze")
        if not started:
            self._append({"event": "score_started", "tests_sha256": digest,
                          "manifest_sha256": seals[-1]["manifest_sha256"]})
        return manifest

    def score(self, holdout_dir: Path, test_files: list[Path], fn, root: Path | None = None,
              identity: dict | None = None) -> list[dict]:
        """Score every sealed item exactly once. Resumable: items already recorded in the ledger
        are not re-judged. Idempotent: after `score_completed`, calling again (with unchanged
        hashes) returns the recorded results without judging anything."""
        manifest = self.authorize_scoring(holdout_dir, test_files, root, identity, resume=True)
        ev = self.events()
        done = {e["item"]: e["result"] for e in ev if e["event"] == "score_item"}
        if any(e["event"] == "score_completed" for e in ev):
            return [done[k] for k in sorted(manifest["files"])]
        for name in sorted(manifest["files"]):
            if name in done:
                continue
            res = fn(name, holdout_dir / name)
            self._append({"event": "score_item", "item": name, "result": res})
            done[name] = res
        results = [done[k] for k in sorted(manifest["files"])]
        self._append({"event": "score_completed", "n_items": len(results), "results_sha256": hashlib.sha256(
            json.dumps(results, sort_keys=True).encode()).hexdigest()})
        return results


def _common_root(files: list[Path]) -> str:
    import os
    ps = [str(Path(f).resolve()) for f in files]
    c = os.path.commonpath(ps) if ps else "/"
    return c if Path(c).is_dir() else str(Path(c).parent)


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
