"""Human review recording (Phase B3).

Append-only, hash-chained JSONL. Every entry records the reviewer identity, timestamp,
contract hash and decision. Independence is NOT stored or declared here: it is computed by
crucible.team from team.toml and contract authorship. Conflicting verdicts from different
reviewers are preserved and must be settled by an explicit `resolution` entry from an
adjudicator; until then the item is reported as a conflict and never counts as approved.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
from pathlib import Path

from crucible import contract as C

ACTIONS = {"scenario_verdict", "alt_reading", "twin_review", "survivor_adjudication", "manual_correction",
           "note", "resolution"}
# action -> (item key, verdict key)
ITEMS = {"scenario_verdict": "scenario", "twin_review": "twin", "survivor_adjudication": "item"}
ADJUDICATIONS = ("true_miss", "permitted")


class ReviewError(ValueError):
    pass


class ReviewLog:
    def __init__(self, path: Path, registry=None, authorship_file: Path | None = None,
                 derived_from: tuple[str, list[str]] | None = None):
        """`authorship_file` / `derived_from` feed the same authorship calculation that
        certification uses (team.contract_authors), so an adjudicator is checked against the
        full author set: team.toml, authorship.json, parent authors and repairers."""
        self.path = Path(path)
        self.registry = registry
        self.authorship_file = authorship_file
        self.derived_from = derived_from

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

    def record(self, *, contract: dict, who: str, action: str, **payload) -> dict:
        if "independent" in payload:
            raise ReviewError("independence is computed from team.toml, never declared by the caller")
        if action not in ACTIONS:
            raise ReviewError(f"unknown review action {action}")
        if not who.strip():
            raise ReviewError("review entries need a reviewer identity")
        if self.registry is not None and self.registry.get(who) is None:
            raise ReviewError(f"{who!r} is not an identity in team.toml")
        if action in ITEMS and ITEMS[action] not in payload:
            raise ReviewError(f"{action} needs {ITEMS[action]!r}")
        if action in ITEMS and "verdict" not in payload:
            raise ReviewError(f"{action} needs a verdict")
        if action == "survivor_adjudication" and payload["verdict"] not in ADJUDICATIONS:
            raise ReviewError(f"bad adjudication {payload['verdict']}")
        if action == "resolution":
            if payload.get("of") not in ITEMS or "target" not in payload or "decision" not in payload:
                raise ReviewError("resolution needs of=<action>, target=<item id>, decision=<verdict>")
            if self.registry is None:
                raise ReviewError("a resolution needs the team registry to check the adjudicator")
            from crucible.team import contract_authors, reviewer_problems
            authors = contract_authors(self.registry, C.sha256_of(contract), self.authorship_file,
                                       self.derived_from)
            if authors is None:
                raise ReviewError(f"{who} may not adjudicate: contract authorship is unknown, so "
                                  "author exclusion cannot be checked")
            probs = reviewer_problems(self.registry, who, authors, contract.get("task_id"),
                                      role_key="adjudicator_role")
            if probs:
                raise ReviewError(f"{who} may not adjudicate: {probs}")
        lines = self.path.read_text().splitlines() if self.path.exists() else []
        self.entries()  # verifies the chain before appending
        e = {"prev": hashlib.sha256(lines[-1].encode()).hexdigest() if lines else "",
             "contract_sha256": C.sha256_of(contract), "who": who,
             "when": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
             "action": action, **payload}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(json.dumps(e, sort_keys=True) + "\n")
        return e

    # ---------------------------------------------------------------- folding
    def _mine(self, contract: dict) -> list[dict]:
        h = C.sha256_of(contract)
        return [e for e in self.entries() if e["contract_sha256"] == h]

    def fold(self, contract: dict, action: str) -> tuple[dict, list[dict]]:
        """{item: decision} for settled items, and the list of conflicts (all verdicts kept).
        Each reviewer's latest verdict counts; differing reviewers -> conflict until resolved
        by a later `resolution` entry."""
        key = ITEMS[action]
        mine = self._mine(contract)
        latest: dict[str, dict[str, dict]] = {}
        history: dict[str, list[dict]] = {}
        for i, e in enumerate(mine):
            if e["action"] == action:
                it = e[key]
                latest.setdefault(it, {})[e["who"]] = {"verdict": e["verdict"], "reason": e.get("reason", ""), "i": i}
                history.setdefault(it, []).append({"who": e["who"], "when": e["when"], "verdict": e["verdict"],
                                                   "reason": e.get("reason", "")})
        res = {}
        for i, e in enumerate(mine):
            if e["action"] == "resolution" and e["of"] == action:
                res[e["target"]] = {"decision": e["decision"], "by": e["who"], "when": e["when"], "i": i}
        settled, conflicts = {}, []
        for it, per in latest.items():
            vs = {v["verdict"] for v in per.values()}
            r = res.get(it)
            last_vote = max(v["i"] for v in per.values())
            if len(vs) == 1 and (r is None or r["i"] < last_vote):
                settled[it] = next(iter(per.values()))
            elif r is not None and r["i"] > last_vote:
                settled[it] = {"verdict": r["decision"], "reason": f"resolved by {r['by']}"}
                if len(vs) > 1:
                    conflicts.append({"item": it, "action": action, "verdicts": history[it], "resolved": True,
                                      "resolution": {k: r[k] for k in ("decision", "by", "when")}})
            else:
                conflicts.append({"item": it, "action": action, "verdicts": history[it], "resolved": False})
        return settled, conflicts

    def to_review(self, contract: dict) -> dict:
        """Fold into the record crucible.contract.validate_review expects. Unresolved conflicts
        become verdict 'conflict' (a review error). Entries for other contract versions are ignored."""
        h = C.sha256_of(contract)
        es = self.entries()
        mine = [e for e in es if e["contract_sha256"] == h]
        settled, conflicts = self.fold(contract, "scenario_verdict")
        verdicts = {k: {"verdict": v["verdict"], "reason": v.get("reason", "")} for k, v in settled.items()}
        for c in conflicts:
            if not c["resolved"]:
                verdicts[c["item"]] = {"verdict": "conflict",
                                       "reason": "; ".join(f"{v['who']}={v['verdict']}" for v in c["verdicts"])}
        alts = [{"req": e["req"], "reading": e["reading"], "resolution": e["resolution"]}
                for e in mine if e["action"] == "alt_reading"]
        scen_ids = {s["id"] for s in contract["scenarios"]}
        covered = {}
        for e in mine:
            if e["action"] == "scenario_verdict":
                covered.setdefault(e["who"], set()).add(e["scenario"])
        full = sorted(w for w, s in covered.items() if scen_ids <= s)
        all_conf = conflicts + self.fold(contract, "twin_review")[1] + self.fold(contract, "survivor_adjudication")[1]
        return {"contract_sha256": h, "verdicts": verdicts, "alt_readings": alts,
                "reviewer": {"ids": full, "names": sorted({e["who"] for e in mine})},
                "conflicts": all_conf,
                "human": [{"who": e["who"], "when": e["when"], "action": e["action"]} for e in mine],
                "stale_entries_ignored": len(es) - len(mine)}

    def reviewed_twins(self, contract: dict) -> set[str]:
        settled, _ = self.fold(contract, "twin_review")
        return {t for t, v in settled.items() if v["verdict"] == "wrong_as_targeted"}

    def adjudications(self, contract: dict) -> dict[str, str]:
        settled, _ = self.fold(contract, "survivor_adjudication")
        out = {}
        for it, v in settled.items():
            if v["verdict"] not in ADJUDICATIONS:
                raise ReviewError(f"bad adjudication {v['verdict']}")
            out[it] = v["verdict"]
        return out


def reviewer_ids_of(review: dict) -> list[str]:
    """Reviewer identities from a folded log or a static review.yaml (whose `independent`
    field, if any, is ignored)."""
    r = review.get("reviewer") or {}
    ids = r.get("ids") or ([r["id"]] if r.get("id") else [])
    return [str(i) for i in ids]
