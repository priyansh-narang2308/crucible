"""Human review recording. Append-only JSONL, each entry bound to the contract hash it
reviews, with who/when/what and whether the reviewer is independent of the contract author.
Twin reviews are what turn an attributed twin into a counted witness."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
from pathlib import Path

from crucible import contract as C

ACTIONS = {"scenario_verdict", "alt_reading", "twin_review", "survivor_adjudication", "manual_correction", "note"}


class ReviewError(ValueError):
    pass


class ReviewLog:
    def __init__(self, path: Path):
        self.path = Path(path)

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        out, prev = [], ""
        for ln in self.path.read_text().splitlines():
            e = json.loads(ln)
            if e.get("prev") != prev:
                raise ReviewError("review log chain broken: an entry was edited or removed")
            prev = hashlib.sha256(ln.encode()).hexdigest()
            out.append(e)
        return out

    def record(self, *, contract: dict, who: str, action: str, independent: bool, **payload) -> dict:
        if action not in ACTIONS:
            raise ReviewError(f"unknown review action {action}")
        if not who.strip():
            raise ReviewError("review entries need a reviewer name")
        lines = self.path.read_text().splitlines() if self.path.exists() else []
        self.entries()  # verifies the chain before appending
        e = {"prev": hashlib.sha256(lines[-1].encode()).hexdigest() if lines else "",
             "contract_sha256": C.sha256_of(contract), "who": who, "independent": bool(independent),
             "when": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
             "action": action, **payload}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(json.dumps(e, sort_keys=True) + "\n")
        return e

    def to_review(self, contract: dict) -> dict:
        """Fold the log into the review record crucible.contract.validate_review expects.
        Entries for another contract version are ignored (and counted)."""
        h = C.sha256_of(contract)
        es = self.entries()
        mine = [e for e in es if e["contract_sha256"] == h]
        verdicts = {e["scenario"]: {"verdict": e["verdict"], "reason": e.get("reason", "")}
                    for e in mine if e["action"] == "scenario_verdict"}
        alts = [{"req": e["req"], "reading": e["reading"], "resolution": e["resolution"]}
                for e in mine if e["action"] == "alt_reading"]
        reviewers = {e["who"] for e in mine}
        return {"contract_sha256": h, "verdicts": verdicts, "alt_readings": alts,
                "reviewer": {"names": sorted(reviewers),
                             "independent": bool(mine) and all(e["independent"] for e in mine)},
                "human": [{"who": e["who"], "when": e["when"], "action": e["action"]} for e in mine],
                "stale_entries_ignored": len(es) - len(mine)}

    def reviewed_twins(self, contract: dict) -> set[str]:
        h = C.sha256_of(contract)
        return {e["twin"] for e in self.entries() if e["contract_sha256"] == h
                and e["action"] == "twin_review" and e.get("verdict") == "wrong_as_targeted"}

    def adjudications(self, contract: dict) -> dict[str, str]:
        h = C.sha256_of(contract)
        out = {}
        for e in self.entries():
            if e["contract_sha256"] == h and e["action"] == "survivor_adjudication":
                if e["verdict"] not in ("true_miss", "permitted"):
                    raise ReviewError(f"bad adjudication {e['verdict']}")
                out[e["item"]] = e["verdict"]
        return out
