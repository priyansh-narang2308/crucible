"""Team registry, contract authorship and computed review independence (Phase B3)."""
from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TEAM = Path(__file__).resolve().parents[2] / "team.toml"


class TeamError(ValueError):
    pass


@dataclass
class Registry:
    raw: dict
    sha256: str

    @property
    def rules(self) -> dict:
        return self.raw.get("rules", {})

    def identities(self) -> dict[str, dict]:
        out = {}
        for m in self.raw.get("member", []) + self.raw.get("agent", []):
            if m["id"] in out:
                raise TeamError(f"duplicate identity {m['id']} in team.toml")
            out[m["id"]] = m
        return out

    def get(self, ident: str) -> dict | None:
        return self.identities().get(ident)

    def is_placeholder(self, ident: str) -> bool:
        return ident.startswith(self.rules.get("placeholder_prefix", "UNASSIGNED"))

    def authors_of(self, contract_sha256: str) -> list[str] | None:
        for c in self.raw.get("contract", []):
            if c["sha256"] == contract_sha256:
                return list(c["authors"])
        return None

    def assignment(self, ident: str) -> list[str] | None:
        for a in self.raw.get("assignment", []):
            if a["member"] == ident:
                return list(a["tasks"])
        return None


def load(path: Path | None = None) -> Registry:
    p = Path(path or DEFAULT_TEAM)
    if not p.exists():
        raise TeamError(f"no team registry at {p}")
    data = p.read_bytes()
    reg = Registry(tomllib.loads(data.decode()), hashlib.sha256(data).hexdigest())
    reg.identities()  # validates uniqueness
    return reg


def authorship(reg: Registry, contract_sha256: str, authorship_file: Path | None = None) -> list[str] | None:
    """Authors of a contract version: team.toml [[contract]] entries plus an authorship.json
    written by the generator. None means authorship is unknown (independence cannot be shown)."""
    authors = set(reg.authors_of(contract_sha256) or [])
    known = reg.authors_of(contract_sha256) is not None
    if authorship_file and Path(authorship_file).exists():
        a = json.loads(Path(authorship_file).read_text())
        if a.get("contract_sha256") == contract_sha256:
            authors |= set(a.get("authors", []))
            known = True
    return sorted(authors) if known else None


def contract_authors(reg: Registry, contract_sha256: str, authorship_file: Path | None = None,
                     derived_from: tuple[str, list[str]] | None = None) -> list[str] | None:
    """The single authorship calculation used by certification AND adjudication: team.toml
    [[contract]] entries, authorship.json, and for a derived (e.g. repaired) contract the
    parent contract's authors plus the editors. None = unknown."""
    authors = authorship(reg, contract_sha256, authorship_file)
    if derived_from is not None:
        parent = authorship(reg, derived_from[0], authorship_file)
        if parent is not None:
            authors = sorted(set(authors or []) | set(parent) | set(derived_from[1]))
    return authors


def reviewer_problems(reg: Registry, ident: str, authors: list[str], task_id: str | None,
                      role_key: str = "reviewer_role") -> list[str]:
    """Why `ident` cannot act as an independent reviewer (empty list = eligible)."""
    m = reg.get(ident)
    if m is None:
        return [f"{ident!r} is not in team.toml"]
    out = []
    if reg.is_placeholder(ident):
        out.append(f"{ident} is a placeholder identity, not a real team member")
    if m.get("kind") != reg.rules.get("reviewer_kind", "human"):
        out.append(f"{ident} is a {m.get('kind')}, not a human")
    role = reg.rules.get(role_key, "contract_reviewer")
    if role not in m.get("roles", []):
        out.append(f"{ident} lacks role {role}")
    if ident in authors:
        out.append(f"{ident} authored this contract")
    allowed = reg.assignment(ident)
    if allowed is not None and task_id not in allowed:
        out.append(f"{ident} is not assigned to review task {task_id}")
    return out


def assess_independence(reg: Registry, contract: dict, contract_sha256: str, reviewer_ids: list[str],
                        authorship_file: Path | None = None, derived_from: tuple[str, list[str]] | None = None) -> dict:
    """Returns {status: PASS|WEAK|NOT_RUN, independent: bool, reasons, authors, eligible}.
    `derived_from` = (parent contract sha256, added authors) for a contract produced by editing
    a parent (e.g. the repair loop): its authors are the parent's authors plus the editors."""
    authors = contract_authors(reg, contract_sha256, authorship_file, derived_from)
    rec = {"registry_sha256": reg.sha256, "authors": authors, "reviewers": list(reviewer_ids), "eligible": []}
    if not reviewer_ids:
        return {**rec, "status": "NOT_RUN", "independent": False, "reasons": ["no review recorded"]}
    if authors is None:
        return {**rec, "status": "NOT_RUN", "independent": False,
                "reasons": ["contract authorship is not recorded (team.toml [[contract]] or authorship.json)"]}
    reasons = []
    for rid in reviewer_ids:
        probs = reviewer_problems(reg, rid, authors, contract.get("task_id"))
        if probs:
            reasons += probs
        else:
            rec["eligible"].append(rid)
    if rec["eligible"]:
        return {**rec, "status": "PASS", "independent": True, "reasons": []}
    return {**rec, "status": "WEAK", "independent": False,
            "reasons": ["no independent reviewer: " + "; ".join(reasons)]}
