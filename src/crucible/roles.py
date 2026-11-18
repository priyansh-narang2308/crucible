"""Generation roles. Every prompt is assembled through crucible.flow.assemble, so a role can
only receive the artifact kinds it is allowed (e.g. the test author never sees the reference)
and no prompt can carry sealed holdout content. Outputs are parsed strictly and validated;
anything malformed is an error for the repair loop, never silently patched up."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path, PurePosixPath

import yaml

from crucible import contract as C
from crucible import projections as PJ
from crucible.flow import Artifact, SealedSet, assemble
from crucible.llm import Provider

TEMPLATES = {
    "contract_author": """You write an executable feature contract for a Python repository.

## Repository profile
{profile}

## Feature seed (human-written)
{seed}

Return ONE ```yaml block: a contract with keys summary, interfaces, requirements (id, kind, rule),
scenarios (id, req, visibility public|private, kind positive|negative|boundary, steps, expect),
non_goals and regression.protected_paths. Every requirement needs a public positive, a public
negative, a boundary and a private scenario. Use only symbols that exist or that interfaces declare.
""",
    "reference_implementer": """Implement this feature in the repository.

## Instruction
{instruction}

## Contract (public projection: rules, interfaces, public examples, non-goals)
{contract}

## Relevant source
{source}

Return ONE ```json block: {{"files": {{"<relative path>": "<full new content>"}}, "delete": ["<path>"]}}.
""",
    "test_author": """Add PRIVATE scenarios that a correct implementation passes and plausible wrong
implementations fail. You do not see any implementation.

## Contract
{contract}

## Public interfaces
{interfaces}

Return ONE ```yaml block: a list of scenarios in the contract's scenario format, each with
visibility: private and a new id.
""",
    "twin_generator_discovery": """Write near-miss WRONG implementations of the reference below:
each must violate exactly one stated requirement while satisfying all others.

## Requirements and public examples
{contract}

## Reference patch
{reference}

Return ONE ```json block: [{{"id": "twin_<req>_<slug>", "target": "<req id>", "files": {{"<path>": "<full content>"}}}}].
""",
}


class RoleOutputError(ValueError):
    pass


def _block(text: str, lang: str) -> str:
    m = re.findall(rf"```{lang}\s*\n(.*?)```", text, flags=re.S)
    if len(m) != 1:
        raise RoleOutputError(f"expected exactly one ```{lang} block, found {len(m)}")
    return m[0]


def _safe_rel(p: str) -> str:
    pp = PurePosixPath(p)
    if pp.is_absolute() or ".." in pp.parts or not pp.parts or pp.parts[0] == ".git":
        raise RoleOutputError(f"unsafe path in model output: {p!r}")
    return pp.as_posix()


def write_files(dest: Path, files: dict[str, str]) -> Path:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for rel, text in files.items():
        if not isinstance(text, str):
            raise RoleOutputError(f"file content for {rel} is not text")
        p = dest / _safe_rel(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return dest


def author_contract(llm: Provider, profile: dict, seed: str, repo: Path, sealed: SealedSet | None = None) -> dict:
    prompt = assemble("contract_author", [Artifact("repo_profile", "profile", json.dumps(profile, indent=1)),
                                          Artifact("seed", "seed", seed)], TEMPLATES["contract_author"], sealed)
    c = yaml.safe_load(_block(llm.complete("contract_author", prompt), "yaml"))
    if not isinstance(c, dict):
        raise RoleOutputError("contract is not a mapping")
    rep, gr = C.validate(c), C.grounding(c, repo)
    if not rep.ok or not gr.ok:
        raise RoleOutputError(f"contract invalid: {rep.errors + gr.errors}")
    return c


def add_private_scenarios(llm: Provider, contract: dict, sealed: SealedSet | None = None) -> dict:
    prompt = assemble("test_author", [Artifact("contract_tests", "contract", PJ.for_test_author(contract)),
                                      Artifact("repo_interfaces", "interfaces", PJ.interfaces(contract))],
                      TEMPLATES["test_author"], sealed)
    new = yaml.safe_load(_block(llm.complete("test_author", prompt), "yaml"))
    if not isinstance(new, list) or not all(isinstance(s, dict) and s.get("visibility") == "private" for s in new):
        raise RoleOutputError("test author must return a list of private scenarios")
    ids = {s["id"] for s in contract["scenarios"]}
    if any(s.get("id") in ids for s in new):
        raise RoleOutputError("test author reused an existing scenario id")
    out = {**contract, "scenarios": contract["scenarios"] + new}
    rep = C.validate(out)
    if not rep.ok:
        raise RoleOutputError(f"contract invalid after private scenarios: {rep.errors}")
    return out


def implement_reference(llm: Provider, contract: dict, source: str, dest: Path,
                        sealed: SealedSet | None = None) -> tuple[Path, tuple[str, ...]]:
    prompt = assemble("reference_implementer", [
        Artifact("instruction", "instruction", C.render_instruction(contract)),
        Artifact("contract_public", "contract", PJ.for_reference(contract)),
        Artifact("repo_source", "source", source)], TEMPLATES["reference_implementer"], sealed,
        private=PJ.private_guard(contract))
    d = json.loads(_block(llm.complete("reference_implementer", prompt), "json"))
    return write_files(dest, d.get("files", {})), tuple(_safe_rel(x) for x in d.get("delete", []))


def generate_twins(llm: Provider, contract: dict, reference_patch: str, dest: Path,
                   sealed: SealedSet | None = None) -> dict[str, tuple[str, Path, bool]]:
    prompt = assemble("twin_generator_discovery", [
        Artifact("contract_twin", "contract", PJ.for_twins(contract)),
        Artifact("reference_patch", "reference", reference_patch)], TEMPLATES["twin_generator_discovery"], sealed,
        private=PJ.private_guard(contract))
    items = json.loads(_block(llm.complete("twin_generator_discovery", prompt), "json"))
    reqs = {q["id"] for q in contract["requirements"]}
    out = {}
    for it in items:
        tid, tgt = it.get("id", ""), it.get("target")
        if not re.fullmatch(r"twin_[A-Za-z0-9_]+", tid) or tgt not in reqs or tid in out:
            raise RoleOutputError(f"bad twin entry {tid!r} -> {tgt!r}")
        # reviewed=False: a generated twin is not a witness until a human reviews it
        out[tid] = (tgt, write_files(dest / tid, it["files"]), False)
    return out
