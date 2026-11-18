"""Bounded automated repair loop (Phase B4).

  discovery mutants -> execute -> classify survivors -> repair packet -> test_repairer role
  -> validate proposed scenarios -> rebuild hidden suite -> reference revalidation
  -> discovery re-execution -> ... (at most `max_iterations`) -> caller freezes the tests
  -> caller scores the sealed holdout once.

The holdout is sealed by the caller BEFORE this loop starts. Every packet is assembled
through crucible.flow with that sealed set, so a survivor whose diff matches a sealed
holdout line is withheld, and any prompt containing sealed content or a sealed path is
refused. The repairer only ever proposes PRIVATE scenarios; anything that would change the
agent-visible instruction is rejected by crucible.package.rebuild_hidden_suite.

Every iteration is recorded: prompt and output sha256, survivors before/after, proposed,
accepted and rejected scenarios (with reasons), reference revalidation and the decision.
Nothing here decides certification.
"""
from __future__ import annotations

import copy
import difflib
import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Callable

import yaml

from crucible import attribution as A
from crucible import contract as C
from crucible import projections as PJ
from crucible.flow import Artifact, FlowViolation, SealedSet, assemble
from crucible.llm import Provider
from crucible.package import make_patch

REPAIR_TEMPLATE = """You are repairing the HIDDEN scenario tests of the contract below. The wrong
implementations listed under "Surviving wrong implementations" were NOT rejected by the
current scenarios. Propose NEW private scenarios so that each is rejected, without rejecting
any implementation the contract allows. Do not change or remove existing scenarios.

## Contract (requirements, non-goals and current scenarios)
{contract}

## Public interfaces
{interfaces}

## Surviving wrong implementations (diff against the reference)
{survivors}

Return ONE ```yaml block: a list of scenarios in the contract's scenario format, each with
visibility: private, a new id matching ^S[0-9A-Za-z_]+$, and req naming exactly one requirement.
"""

_ID = re.compile(r"^S[0-9A-Za-z_]+$")


def _sha(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def diff_text(ref: str, mut: str, rel: str) -> str:
    return "\n".join(difflib.unified_diff(ref.splitlines(), mut.splitlines(), f"a/{rel}", f"b/{rel}",
                                          lineterm="", n=1))


def overlay_with(reference_overlay: Path, rel: str, text: str, td: Path) -> Path:
    d = td / hashlib.sha1((rel + "\0" + text).encode()).hexdigest()[:12]
    if not d.exists():
        shutil.copytree(reference_overlay, d)
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text)
    return d


def run_discovery(judge, repo: Path, reference_overlay: Path, items: list[tuple[str, object]],
                  ref_text: dict[str, str], td: Path, adjudication: dict[str, str]) -> list[dict]:
    out = []
    for rel, m in items:
        r, d = judge(make_patch(repo, overlay_with(reference_overlay, rel, m.source, td)))
        res = A.classify_untargeted(m.mutant_id, r, d)
        res.update(operator=m.operator, line=m.line, description=m.description,
                   adjudication=adjudication.get(m.mutant_id), file=rel,
                   _diff=diff_text(ref_text[rel], m.source, rel))
        out.append(res)
    return out


def survivors(disc: list[dict]) -> list[dict]:
    return [x for x in disc if x["classification"] == "survived" and x.get("adjudication") != "permitted"]


def build_packet(contract: dict, surv: list[dict], sealed: SealedSet) -> tuple[str, list[str], list[dict]]:
    """Returns (prompt, included ids, withheld[{id, reason}]). Raises FlowViolation if the
    assembled prompt itself touches sealed content."""
    included, withheld, blocks = [], [], []
    for x in surv:
        try:
            assemble("test_repairer", [Artifact("discovery_survivor", "s", x["_diff"])], "{s}", sealed)
        except FlowViolation as e:
            withheld.append({"mutant_id": x["mutant_id"], "reason": str(e)})
            continue
        included.append(x["mutant_id"])
        blocks.append(f"### {x['mutant_id']} ({x['operator']}, line {x['line']})\n{x['_diff']}")
    prompt = assemble("test_repairer", [
        Artifact("contract_repair", "contract", PJ.for_repairer(contract)),
        Artifact("repo_interfaces", "interfaces", PJ.interfaces(contract)),
        Artifact("discovery_survivor", "survivors", "\n\n".join(blocks) or "(none)")], REPAIR_TEMPLATE, sealed)
    return prompt, included, withheld


def parse_proposals(text: str, contract: dict) -> tuple[list[dict], list[dict]]:
    """Strict parse + per-scenario validation. Returns (accepted, rejected[{id, reason}])."""
    from crucible.roles import RoleOutputError, _block
    try:
        items = yaml.safe_load(_block(text, "yaml"))
    except (RoleOutputError, yaml.YAMLError) as e:
        return [], [{"id": None, "reason": f"unparseable repairer output: {e}"}]
    if not isinstance(items, list):
        return [], [{"id": None, "reason": "repairer output is not a list"}]
    reqs = {q["id"] for q in contract["requirements"]}
    ids = {s["id"] for s in contract["scenarios"]}
    acc, rej = [], []
    for s in items:
        sid = s.get("id") if isinstance(s, dict) else None
        why = None
        if not isinstance(s, dict):
            why = "not a mapping"
        elif s.get("visibility") != "private":
            why = "repaired scenarios must be private"
        elif not isinstance(sid, str) or not _ID.match(sid):
            why = "bad id"
        elif sid in ids or any(a["id"] == sid for a in acc):
            why = "id already exists"
        elif not isinstance(s.get("req"), list) or len(s["req"]) != 1 or s["req"][0] not in reqs:
            why = "req must name exactly one existing requirement"
        else:
            trial = {**contract, "scenarios": contract["scenarios"] + acc + [s]}
            rep = C.validate(trial)
            if not rep.ok:
                why = f"contract invalid with this scenario: {rep.errors[:3]}"
        if why:
            rej.append({"id": sid, "reason": why})
        else:
            acc.append(s)
    return acc, rej


def repair_loop(*, llm: Provider, contract: dict, task_dir: Path, judge, repo: Path,
                reference_overlay: Path, discovery_items: list, ref_text: dict[str, str], sealed: SealedSet,
                adjudication: dict[str, str], max_iterations: int, log_dir: Path, td: Path,
                rebuild: Callable[[dict, int, str], tuple[Path, object]],
                on_iteration: Callable[[dict], None] | None = None) -> dict:
    """`rebuild(contract, iteration, attempt)` -> (task_dir, judge) for a contract with new
    private scenarios. Returns the final contract/task/judge, final discovery results and the
    iteration records."""
    log_dir.mkdir(parents=True, exist_ok=True)
    contract = copy.deepcopy(contract)
    disc = run_discovery(judge, repo, reference_overlay, discovery_items, ref_text, td, adjudication)
    iterations, decision = [], None
    ref_patch = make_patch(repo, reference_overlay)
    for k in range(1, max_iterations + 1):
        surv = survivors(disc)
        rec: dict = {"iteration": k, "survivors_before": [x["mutant_id"] for x in surv]}
        if not surv:
            decision = "stop: no discovery survivors"
            break
        prompt, included, withheld = build_packet(contract, surv, sealed)
        rec.update(packet_included=included, withheld_by_flow_policy=withheld,
                   prompt_sha256=_sha(prompt), model=llm.model, provider=type(llm).__name__)
        (log_dir / f"iter{k}_prompt.md").write_text(prompt)
        if not included:
            rec["decision"] = decision = "stop: every survivor withheld by the flow policy"
            iterations.append(rec)
            break
        out = llm.complete("test_repairer", prompt)
        (log_dir / f"iter{k}_output.md").write_text(out)
        rec["output_sha256"] = _sha(out)
        acc, rej = parse_proposals(out, contract)
        rec["proposed"] = [s.get("id") if isinstance(s, dict) else None for s in acc] + [r["id"] for r in rej]
        rec["rejected"] = list(rej)
        if not acc:
            rec["decision"] = decision = "stop: no valid scenario proposed"
            iterations.append(rec)
            break
        # reference revalidation: every scenario (old and new) must pass on the reference
        trial = {**contract, "scenarios": contract["scenarios"] + acc}
        try:
            t_dir, t_judge = rebuild(trial, k, "a")
        except ValueError as e:
            rec["rejected"] += [{"id": s["id"], "reason": f"rebuild refused: {e}"} for s in acc]
            rec["decision"] = decision = "stop: rebuild refused"
            iterations.append(rec)
            break
        rr, rd = t_judge(ref_patch)
        bad = [s["id"] for s in acc if not rd["feature"]["scenarios"].get(s["id"], {}).get("pass")]
        rec["reference_revalidation"] = {"reward": rr.get("reward"), "new_failing_on_reference": bad}
        if bad:
            rec["rejected"] += [{"id": i, "reason": "fails on the reference implementation"} for i in bad]
            acc = [s for s in acc if s["id"] not in bad]
            if not acc:
                rec["decision"] = decision = "stop: every proposed scenario fails on the reference"
                iterations.append(rec)
                break
            trial = {**contract, "scenarios": contract["scenarios"] + acc}
            t_dir, t_judge = rebuild(trial, k, "b")
            rr, rd = t_judge(ref_patch)
            rec["reference_revalidation_after_drop"] = {"reward": rr.get("reward")}
        if rr.get("reward") != 1:
            rec["decision"] = decision = "stop: reference no longer earns reward 1 after repair"
            iterations.append(rec)
            break
        rec["accepted"] = [s["id"] for s in acc]
        contract, task_dir, judge = trial, t_dir, t_judge
        disc = run_discovery(judge, repo, reference_overlay, discovery_items, ref_text, td, adjudication)
        after = survivors(disc)
        rec["survivors_after"] = [x["mutant_id"] for x in after]
        rec["killed_by_repair"] = sorted(set(rec["survivors_before"]) - set(rec["survivors_after"]))
        rec["contract_sha256_after"] = C.sha256_of(contract)
        rec["decision"] = "continue" if after else "stop: all survivors killed"
        iterations.append(rec)
        if on_iteration:
            on_iteration(rec)
        if not after:
            decision = rec["decision"]
            break
    else:
        decision = decision or f"stop: max_iterations={max_iterations} reached"
    if decision is None:
        decision = f"stop: max_iterations={max_iterations} reached"
    (log_dir / "iterations.json").write_text(json.dumps(iterations, indent=1, sort_keys=True))
    return {"contract": contract, "task_dir": task_dir, "judge": judge, "discovery": disc,
            "iterations": iterations, "decision": decision, "max_iterations": max_iterations}
