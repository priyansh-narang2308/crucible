"""Requirement-level attribution of wrong twins / mutants, and requirement status.

A twin targeted at requirement T gets ATTRIBUTED credit only when:
  * at least one scenario tagged exactly {T} fails, and
  * every scenario that does not mention T passes (other requirements still satisfied), and
  * every regression obligation passes (no unrelated breakage).
Scenarios tagged with T *and* other requirements may fail without blocking credit,
but never earn it on their own.

Everything else is classified separately and never counted as a detection of T.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

CLASSES = ("attributed", "collateral", "misattributed", "survived", "invalid")


@dataclass
class TwinResult:
    twin_id: str
    target: str
    classification: str
    failing_target_only: list[str]
    failing_shared: list[str]
    failing_other: list[str]
    failing_regression: list[str]
    invalid_reason: str | None = None
    reviewed: bool = False

    def to_dict(self):
        return asdict(self)


def classify(twin_id: str, target: str, reward: dict, detail: dict, reviewed: bool = False) -> TwinResult:
    """`reward`/`detail` are the judge's reward.json / crucible_result.json for this twin."""
    if reward.get("judge_error"):
        return TwinResult(twin_id, target, "invalid", [], [], [], [], "judge_error", reviewed)
    if not reward.get("patch_ok") or not reward.get("export_ok", 1):
        why = "patch_rejected_or_not_applied"
        return TwinResult(twin_id, target, "invalid", [], [], [], [], why, reviewed)
    if reward.get("tamper"):
        return TwinResult(twin_id, target, "invalid", [], [], [], [], "tamper_flag", reviewed)
    feat = detail["feature"]
    if feat["run"].get("timed_out"):
        return TwinResult(twin_id, target, "invalid", [], [], [], [], "timeout", reviewed)
    scen = feat["scenarios"]
    if scen and all(not s["pass"] and s["why"] == "no observation" for s in scen.values()):
        return TwinResult(twin_id, target, "invalid", [], [], [], [], "runner_produced_no_output", reviewed)
    t_only = sorted(sid for sid, s in scen.items() if not s["pass"] and s["req"] == [target])
    shared = sorted(sid for sid, s in scen.items() if not s["pass"] and target in s["req"] and len(s["req"]) > 1)
    other = sorted(sid for sid, s in scen.items() if not s["pass"] and target not in s["req"])
    reg = sorted(k for k, ok in detail["regression"]["tests"].items() if not ok)
    if detail["regression"].get("error"):
        reg = reg or ["<no junit>"]
    if t_only and not other and not reg:
        c = "attributed"
    elif (t_only or shared) and (other or reg):
        c = "collateral"
    elif not t_only and not shared and (other or reg):
        c = "misattributed"
    elif not t_only and shared and not other and not reg:
        c = "collateral"  # only multi-requirement scenarios caught it: not isolated
    else:
        c = "survived"
    return TwinResult(twin_id, target, c, t_only, shared, other, reg, None, reviewed)


@dataclass
class ReqStatus:
    req: str
    status: str  # CERTIFIED | WEAK | REJECTED
    reasons: list[str]
    counts: dict


def requirement_status(req: str, contract: dict, ref_detail: dict, base_detail: dict,
                       twins: list[TwinResult], survivor_adjudication: dict[str, str],
                       review_ok: bool, min_twins: int = 2, review_independent: bool = True) -> ReqStatus:
    """Exact certification rule for one requirement (see 15_PRE_IMPLEMENTATION_GATE.md §4)."""
    reasons, weak = [], []
    scs = [s for s in contract["scenarios"] if req in s["req"]]
    pub = [s for s in scs if s["visibility"] == "public"]
    if not any(s["kind"] == "positive" for s in pub):
        reasons.append("no public positive witness")
    if not any(s["kind"] == "negative" for s in pub):
        reasons.append("no public negative witness")
    if not any(s["kind"] == "boundary" for s in scs):
        reasons.append("no boundary example")
    if not any(s["visibility"] == "private" for s in scs):
        reasons.append("no private scenario")
    ref_s = ref_detail["feature"]["scenarios"]
    base_s = base_detail["feature"]["scenarios"]
    if not all(ref_s[s["id"]]["pass"] for s in scs):
        reasons.append("reference fails a scenario of this requirement")
    if not any(not base_s[s["id"]]["pass"] for s in scs):
        reasons.append("no scenario fails on the base (requirement not new behaviour)")
    if not review_ok:
        reasons.append("contract review not clean")
    if not review_independent:
        weak.append("contract review not independent of the contract author")
    mine = [t for t in twins if t.target == req]
    valid = [t for t in mine if t.classification != "invalid"]
    att = [t for t in valid if t.classification == "attributed"]
    true_miss = [t for t in valid if t.classification == "survived"
                 and survivor_adjudication.get(t.twin_id) == "true_miss"]
    unresolved = [t for t in valid if t.classification == "survived"
                  and survivor_adjudication.get(t.twin_id) not in ("true_miss", "permitted")]
    misatt = [t for t in valid if t.classification == "misattributed"]
    if true_miss:
        reasons.append(f"{len(true_miss)} wrong twin(s) survive: tests are blind to them")
    if misatt:
        reasons.append(f"{len(misatt)} twin(s) caught only by other requirements' scenarios")
    collateral = [t for t in valid if t.classification == "collateral"]
    witnesses = [t for t in att if t.reviewed]
    unreviewed = [t for t in att if not t.reviewed]
    if not att:
        weak.append("no attributed kill")
    if len(witnesses) < min_twins:
        weak.append(f"fewer than {min_twins} reviewed, isolated attributed witnesses "
                    f"(have {len(witnesses)}; collateral={len(collateral)} and misattributed={len(misatt)} never count)")
    if unreviewed:
        weak.append(f"{len(unreviewed)} attributed twin(s) not reviewed (not counted as witnesses)")
    if unresolved:
        weak.append(f"{len(unresolved)} unresolved survivor(s)")
    counts = {c: sum(1 for t in mine if t.classification == c) for c in CLASSES}
    counts["witnesses"] = len(witnesses)
    counts["required_witnesses"] = min_twins
    if reasons:
        return ReqStatus(req, "REJECTED", reasons + weak, counts)
    if weak:
        return ReqStatus(req, "WEAK", weak, counts)
    return ReqStatus(req, "CERTIFIED", [], counts)


def task_status(req_statuses: dict[str, str], contract: dict, *, reference_reward: float, base_reward: float,
                task_blockers: list[str] | None = None) -> tuple[str, list[str]]:
    """CERTIFIED only when every mandatory requirement is CERTIFIED and the task-level checks
    hold. Any REJECTED mandatory requirement or task blocker -> NOT_CERTIFIED; otherwise any
    WEAK mandatory requirement -> WEAK. Requirements are mandatory unless `mandatory: false`."""
    reasons = list(task_blockers or [])
    if reference_reward != 1:
        reasons.append("reference does not earn reward 1")
    if base_reward != 0:
        reasons.append("unmodified base already earns reward")
    mandatory = [q["id"] for q in contract["requirements"] if q.get("mandatory", True)]
    if not mandatory:
        reasons.append("contract has no mandatory requirement")
    missing = [r for r in mandatory if r not in req_statuses]
    if missing:
        reasons.append(f"no status for mandatory requirement(s) {missing}")
    rej = [r for r in mandatory if req_statuses.get(r) == "REJECTED"]
    weak = [r for r in mandatory if req_statuses.get(r) == "WEAK"]
    if rej:
        reasons.append(f"mandatory requirement(s) REJECTED: {rej}")
    if reasons:
        return "NOT_CERTIFIED", reasons + ([f"mandatory requirement(s) WEAK: {weak}"] if weak else [])
    if weak:
        return "WEAK", [f"mandatory requirement(s) WEAK: {weak}"]
    return "CERTIFIED", []


def classify_untargeted(mutant_id: str, reward: dict, detail: dict) -> dict:
    """Mutants have no declared target. A kill is ATTRIBUTED to requirement R only when every
    failing scenario is tagged exactly [R] and every regression obligation passes."""
    base = classify(mutant_id, "*", reward, detail)
    if base.classification == "invalid":
        return {"mutant_id": mutant_id, "classification": "invalid", "req": None,
                "reason": base.invalid_reason, "failing": [], "failing_regression": []}
    scen = detail["feature"]["scenarios"]
    failing = sorted(sid for sid, s in scen.items() if not s["pass"])
    reg = base.failing_regression
    reqsets = {tuple(scen[sid]["req"]) for sid in failing}
    if not failing and not reg:
        c, req = "survived", None
    elif not reg and len(reqsets) == 1 and len(next(iter(reqsets))) == 1:
        c, req = "attributed", next(iter(reqsets))[0]
    else:
        c, req = "collateral", None
    return {"mutant_id": mutant_id, "classification": c, "req": req, "reason": None,
            "failing": failing, "failing_regression": reg}
