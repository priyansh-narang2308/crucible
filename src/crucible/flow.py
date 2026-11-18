"""Information-flow policy for LLM roles. Every prompt is assembled through
`assemble()`, which (1) rejects forbidden artifact kinds per role and (2) scans the
final prompt text for content or paths of sealed holdout artifacts.

This prevents *fitting* artifacts to each other. It does not create statistical
independence between LLM calls.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

ALLOWED: dict[str, set[str]] = {
    "contract_author": {"repo_profile", "extension_map", "seed"},
    "alt_reading_probe": {"contract"},
    "contract_reviewer": {"contract", "repo_source"},
    # Phase B1: generation roles receive role-specific projections (crucible.projections),
    # never the raw "contract" kind.
    "reference_implementer": {"contract_public", "repo_source", "instruction"},
    "test_author": {"contract_tests", "repo_interfaces"},
    "test_repairer": {"contract_repair", "repo_interfaces", "discovery_survivor"},
    "twin_generator_discovery": {"contract_twin", "reference_patch"},
    "twin_generator_holdout": {"contract_twin", "reference_patch"},
    "baseline_generator": {"repo_source", "seed"},
}
FORBIDDEN_ALWAYS = {"holdout_artifact", "expected_values_private", "judging_set", "acceptance_examples"}


class FlowViolation(RuntimeError):
    pass


@dataclass(frozen=True)
class Artifact:
    kind: str
    name: str
    text: str
    path: str = ""

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()


def _shingles(text: str, min_len: int = 24) -> set[str]:
    return {ln.strip() for ln in text.splitlines() if len(ln.strip()) >= min_len}


@dataclass
class SealedSet:
    """Content fingerprint of sealed artifacts (holdout twins, judging set, acceptance examples)."""
    roots: list[Path]
    shingles: set[str]
    hashes: set[str]

    @classmethod
    def from_dirs(cls, dirs: list[Path]) -> "SealedSet":
        sh, hs = set(), set()
        for d in dirs:
            for p in d.rglob("*"):
                if p.is_file() and p.name != "MANIFEST.json":
                    t = p.read_text(errors="replace")
                    sh |= _shingles(t)
                    hs.add(hashlib.sha256(p.read_bytes()).hexdigest())
        return cls([d.resolve() for d in dirs], sh, hs)

    @classmethod
    def from_texts(cls, roots: list[Path], lines: list[str], min_len: int = 12) -> "SealedSet":
        """Seal specific distinguishing lines (e.g. the mutated lines of holdout items) instead
        of whole files, so shared context the role legitimately knows is not a false leak."""
        sh = {ln.strip() for ln in lines if len(ln.strip()) >= min_len}
        return cls([Path(r).resolve() for r in roots], sh, set())


def assemble(role: str, artifacts: list[Artifact], template: str, sealed: SealedSet | None = None,
             private: dict | None = None) -> str:
    """`private` is crucible.projections.private_guard(contract). It is REQUIRED for roles that
    must never see private scenarios; the finished prompt (template + every artifact) is
    scanned for private ids, private step lines and private expected values."""
    from crucible.projections import PRIVATE_BLIND_ROLES, private_hits
    if role in PRIVATE_BLIND_ROLES and private is None:
        raise FlowViolation(f"role {role} must be assembled with a private-scenario guard")
    if role not in ALLOWED:
        raise FlowViolation(f"unknown role {role}")
    for a in artifacts:
        if a.kind in FORBIDDEN_ALWAYS or a.kind not in ALLOWED[role]:
            raise FlowViolation(f"role {role} may not receive artifact kind {a.kind} ({a.name})")
        if sealed and a.path:
            rp = Path(a.path).resolve()
            if any(rp == r or r in rp.parents for r in sealed.roots):
                raise FlowViolation(f"artifact {a.name} lies under a sealed directory")
    body = template.format(**{a.name: a.text for a in artifacts})
    if private is not None and role in PRIVATE_BLIND_ROLES:
        hits = private_hits(body, private)
        if hits:
            raise FlowViolation(f"prompt for {role} contains private information: {hits[:5]}")
    if sealed:
        leaked = [s for s in sealed.shingles if s in body]
        if leaked:
            raise FlowViolation(f"prompt for {role} contains {len(leaked)} line(s) of sealed content")
        for h in sealed.hashes:
            if h in body:
                raise FlowViolation(f"prompt for {role} contains a sealed artifact hash")
        for r in sealed.roots:
            if str(r) in body:
                raise FlowViolation(f"prompt for {role} mentions a sealed path")
    return body
