"""Certification policy and the deterministic task decision (Phase B2).

The policy lives in `certification.toml`. A certificate is the list of gates (each PASS, WEAK,
FAIL or NOT_RUN with reasons), the requirement statuses, and the status derived from them by
`decide`. There is no quality score: only explicit rules, each of which names its blocker.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_POLICY = Path(__file__).resolve().parents[2] / "certification.toml"

PASS, WEAK, FAIL, NOT_RUN = "PASS", "WEAK", "FAIL", "NOT_RUN"
GATE_STATES = (PASS, WEAK, FAIL, NOT_RUN)
CERTIFIED, NOT_CERTIFIED = "CERTIFIED", "NOT_CERTIFIED"
TASK_STATES = (CERTIFIED, WEAK, NOT_CERTIFIED, NOT_RUN)
TRUST_ORDER = ("in_process_junit", "isolated_targetable", "independent_oracle")


class PolicyError(ValueError):
    pass


@dataclass
class Policy:
    raw: dict
    sha256: str
    path: str

    def __getitem__(self, k):
        return self.raw[k]

    @property
    def content_sha256(self) -> str:
        """Hash of every rule EXCEPT the [review] section. Approvals bind to this value, so
        changing any threshold, gate or rule invalidates every earlier approval."""
        body = {k: v for k, v in self.raw.items() if k != "review"}
        return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    @property
    def approvals_path(self) -> Path:
        return (Path(self.path).parent / self.raw["review"]["approvals_log"]).resolve()


def load(path: Path | None = None) -> Policy:
    p = Path(path or DEFAULT_POLICY)
    if not p.exists():
        raise PolicyError(f"no certification policy at {p}")
    data = p.read_bytes()
    raw = tomllib.loads(data.decode())
    _validate(raw)
    return Policy(raw, hashlib.sha256(data).hexdigest(), str(p))


def _validate(r: dict) -> None:
    need = {"review": {"approvals_log"}, "decision": {"mandatory_gates", "missing_evidence"},
            "holdout": {"min_valid", "max_invalid_share", "max_unresolved_share", "min_detection_share",
                        "min_attributed_share", "zero_detection", "min_attributed_per_requirement",
                        "timeout", "invalid_policy"},
            "regression": {"required_trust"}, "repair": {"max_iterations"}}
    for sec, keys in need.items():
        missing = keys - set(r.get(sec, {}))
        if missing:
            raise PolicyError(f"certification.toml [{sec}] lacks {sorted(missing)}")
    legacy = {"status", "approved_by", "approved_on"} & set(r["review"])
    if legacy:
        raise PolicyError(f"certification.toml [review] {sorted(legacy)}: approval is recorded in the approvals "
                          "log by registered approvers (crucible policy-approve), never declared in the policy")
    h = r["holdout"]
    if h["timeout"] not in ("invalid", "killed"):
        raise PolicyError("holdout.timeout must be 'invalid' or 'killed'")
    if h["invalid_policy"] != "exclude":
        raise PolicyError("holdout.invalid_policy supports only 'exclude'")
    if h["zero_detection"] not in (FAIL, WEAK):
        raise PolicyError("holdout.zero_detection must be FAIL or WEAK")
    if r["decision"]["missing_evidence"] != NOT_RUN:
        raise PolicyError("decision.missing_evidence must be NOT_RUN (a missing gate never passes)")
    if r["regression"]["required_trust"] not in TRUST_ORDER:
        raise PolicyError(f"regression.required_trust must be one of {TRUST_ORDER}")
    for k in ("max_invalid_share", "max_unresolved_share", "min_detection_share", "min_attributed_share"):
        if not 0 <= h[k] <= 1:
            raise PolicyError(f"holdout.{k} must be within [0, 1]")
    if int(r["repair"]["max_iterations"]) < 0:
        raise PolicyError("repair.max_iterations must be >= 0")


@dataclass
class Gate:
    name: str
    status: str
    reasons: list[str] = field(default_factory=list)
    evidence: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.status not in GATE_STATES:
            raise PolicyError(f"gate {self.name}: bad status {self.status}")

    def to_dict(self):
        return asdict(self)


# ------------------------------------------------------------------------ gates
class ApprovalError(ValueError):
    pass


def approver_problems(reg, ident: str) -> list[str]:
    """Why `ident` cannot approve the certification policy (empty = eligible)."""
    m = reg.get(ident)
    if m is None:
        return [f"{ident!r} is not in team.toml"]
    out = []
    if reg.is_placeholder(ident):
        out.append(f"{ident} is a placeholder identity")
    if m.get("kind") != "human":
        out.append(f"{ident} is a {m.get('kind')}, not a human")
    role = reg.rules.get("policy_approver_role", "policy_approver")
    if role not in m.get("roles", []):
        out.append(f"{ident} lacks role {role}")
    return out


class PolicyApprovals:
    """Append-only, hash-chained approval history. Each entry binds an identity, a UTC time and
    a decision (approve | revoke) to the policy CONTENT hash. Nothing is ever rewritten."""

    def __init__(self, path: Path, registry):
        self.path, self.registry = Path(path), registry

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        out, prev = [], ""
        for ln in self.path.read_text().splitlines():
            e = json.loads(ln)
            if e.get("prev") != prev:
                raise ApprovalError("policy approval log chain broken: an entry was edited or removed")
            prev = hashlib.sha256(ln.encode()).hexdigest()
            out.append(e)
        return out

    def record(self, pol: Policy, *, who: str, action: str = "approve", reason: str = "") -> dict:
        if action not in ("approve", "revoke"):
            raise ApprovalError(f"unknown approval action {action}")
        probs = approver_problems(self.registry, who)
        if probs:
            raise ApprovalError(f"{who} may not approve the policy: {probs}")
        lines = self.path.read_text().splitlines() if self.path.exists() else []
        self.entries()
        e = {"prev": hashlib.sha256(lines[-1].encode()).hexdigest() if lines else "", "who": who,
             "when": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"), "action": action,
             "policy_content_sha256": pol.content_sha256, "policy_version": pol.raw.get("version"),
             "reason": reason}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(json.dumps(e, sort_keys=True) + "\n")
        return e


def policy_review_gate(pol: Policy, registry=None, approvals_path: Path | None = None) -> Gate:
    """PASS only if a currently eligible approver (registered, non-placeholder human with the
    policy-approval role) approved THIS policy content hash and has not since revoked it."""
    if registry is None:
        from crucible import team as T
        registry = T.load()
    log = PolicyApprovals(approvals_path or pol.approvals_path, registry)
    try:
        hist = log.entries()
    except ApprovalError as e:
        return Gate("policy_review", FAIL, [str(e)], {"approvals_log": str(log.path)})
    h = pol.content_sha256
    latest: dict[str, dict] = {}
    for e in hist:
        if e["policy_content_sha256"] == h:
            latest[e["who"]] = e
    approved = [w for w, e in latest.items() if e["action"] == "approve"]
    eligible = [w for w in approved if not approver_problems(registry, w)]
    ev = {"policy_content_sha256": h, "approvals_log": str(log.path), "history_entries": len(hist),
          "approvals_for_this_hash": approved, "eligible_approvers": eligible,
          "stale_approvals": sorted({e["who"] for e in hist if e["policy_content_sha256"] != h
                                     and e["action"] == "approve"})}
    if eligible:
        return Gate("policy_review", PASS, [], ev)
    why = [f"no eligible approval of policy content {h[:12]}"]
    why += [f"{w}: {p}" for w in approved for p in approver_problems(registry, w)]
    if ev["stale_approvals"]:
        why.append(f"approvals of an earlier policy version do not carry over: {ev['stale_approvals']}")
    return Gate("policy_review", WEAK, why, ev)


def apply_timeout_policy(results: list[dict], pol: Policy) -> list[dict]:
    """Return copies; with timeout='killed' a timed-out item counts as a collateral kill."""
    out = []
    for r in results:
        r = dict(r)
        if r["classification"] == "invalid" and r.get("reason") == "timeout" and pol["holdout"]["timeout"] == "killed":
            r["classification"], r["timeout_counted_as_kill"] = "collateral", True
        out.append(r)
    return out


def holdout_counts(results: list[dict]) -> dict:
    gen = len(results)
    inv = sum(r["classification"] == "invalid" for r in results)
    surv = [r for r in results if r["classification"] == "survived"]
    c = {"generated": gen, "invalid": inv, "valid": gen - inv,
         "attributed": sum(r["classification"] == "attributed" for r in results),
         "collateral": sum(r["classification"] == "collateral" for r in results),
         "misattributed": sum(r["classification"] == "misattributed" for r in results),
         "true_miss": sum(r.get("adjudication") == "true_miss" for r in surv),
         "permitted": sum(r.get("adjudication") == "permitted" for r in surv),
         "unresolved": sum(r.get("adjudication") not in ("true_miss", "permitted") for r in surv),
         "timeouts": sum(r.get("reason") == "timeout" for r in results)}
    c["killed_any"] = c["attributed"] + c["collateral"] + c["misattributed"]
    c["adjudicated"] = c["valid"] - c["permitted"] - c["unresolved"]
    return c


def _share(n: int, d: int) -> float | None:
    return round(n / d, 6) if d else None


def holdout_gate(results: list[dict] | None, pol: Policy, *, executed: bool) -> Gate:
    """`results` are the sealed holdout classifications (after adjudication). `executed` is
    False when scoring never ran or did not complete."""
    h = pol["holdout"]
    if not executed or results is None:
        return Gate("holdout_adequacy", NOT_RUN, ["sealed holdout was not scored"])
    res = apply_timeout_policy(results, pol)
    c = holdout_counts(res)
    ev = {"counts": c, "policy": dict(h)}
    if c["generated"] == 0:
        return Gate("holdout_adequacy", NOT_RUN, ["holdout is empty (no sealed faults generated)"], ev)
    inv_share = c["invalid"] / c["generated"]
    ev["invalid_share"] = round(inv_share, 6)
    if inv_share > h["max_invalid_share"]:
        return Gate("holdout_adequacy", NOT_RUN,
                    [f"holdout unusable: invalid share {c['invalid']}/{c['generated']} > {h['max_invalid_share']}"
                     + (f" ({c['timeouts']} timeout(s), counted invalid by policy)" if c["timeouts"] else "")], ev)
    if c["valid"] < h["min_valid"]:
        return Gate("holdout_adequacy", NOT_RUN,
                    [f"valid holdout denominator {c['valid']} < min_valid {h['min_valid']}"], ev)
    reasons, status = [], PASS
    unres = c["unresolved"] / c["valid"]
    ev["unresolved_share"] = round(unres, 6)
    if unres > h["max_unresolved_share"]:
        status = WEAK
        reasons.append(f"unresolved share {c['unresolved']}/{c['valid']} > {h['max_unresolved_share']}: "
                       "survivors need adjudication")
    if c["adjudicated"] == 0:
        status = WEAK
        reasons.append("no adjudicated holdout items: detection cannot be measured")
        return Gate("holdout_adequacy", status, reasons, ev)
    det = c["killed_any"] / c["adjudicated"]
    att = c["attributed"] / c["adjudicated"]
    ev.update(detection_share=round(det, 6), attributed_share=round(att, 6))
    if c["killed_any"] == 0:
        return Gate("holdout_adequacy", h["zero_detection"],
                    reasons + [f"zero detection: 0/{c['adjudicated']} adjudicated sealed faults detected"], ev)
    if det < h["min_detection_share"]:
        status = WEAK
        reasons.append(f"detection share {c['killed_any']}/{c['adjudicated']} < {h['min_detection_share']}")
    if att < h["min_attributed_share"]:
        status = WEAK
        reasons.append(f"attributed share {c['attributed']}/{c['adjudicated']} < {h['min_attributed_share']}")
    return Gate("holdout_adequacy", status, reasons, ev)


def regression_trust_gate(ref_detail: dict | None, pol: Policy) -> Gate:
    if not ref_detail or "regression" not in ref_detail:
        return Gate("regression_trust", NOT_RUN, ["no regression evidence for the reference"])
    reg = ref_detail["regression"]
    trust = reg.get("trust_level") or "in_process_junit"
    need = pol["regression"]["required_trust"]
    ev = {"observed": trust, "required": need, "mode": reg.get("mode")}
    if trust not in TRUST_ORDER:
        return Gate("regression_trust", FAIL, [f"unknown regression trust level {trust!r}"], ev)
    if TRUST_ORDER.index(trust) < TRUST_ORDER.index(need):
        return Gate("regression_trust", WEAK,
                    [f"regression evidence is {trust!r}, policy requires {need!r}: a candidate can forge "
                     "regression outcomes (residual R-A), so CERTIFIED is blocked"], ev)
    return Gate("regression_trust", PASS, [], ev)


# ---------------------------------------------------------------------- decision
def decide(gates: list[Gate], req_statuses: dict[str, str], contract: dict, pol: Policy) -> tuple[str, list[str]]:
    """Deterministic task status. Returns (status, blockers); every blocker names its source."""
    mandatory_g = list(pol["decision"]["mandatory_gates"])
    by = {g.name: g for g in gates}
    mandatory_r = [q["id"] for q in contract["requirements"] if q.get("mandatory", True)]
    fail, not_run, weak = [], [], []
    if not mandatory_r:
        fail.append("contract: no mandatory requirement")
    for name in mandatory_g:
        g = by.get(name)
        if g is None:
            not_run.append(f"gate {name}: missing (never executed)")
            continue
        tgt = {FAIL: fail, NOT_RUN: not_run, WEAK: weak}.get(g.status)
        if tgt is not None:
            tgt += [f"gate {name} {g.status}: {r}" for r in (g.reasons or ["(no reason recorded)"])]
    for r in mandatory_r:
        s = req_statuses.get(r)
        if s is None:
            not_run.append(f"requirement {r}: no status (not evaluated)")
        elif s == NOT_CERTIFIED:
            fail.append(f"requirement {r}: NOT_CERTIFIED")
        elif s == NOT_RUN:
            not_run.append(f"requirement {r}: NOT_RUN")
        elif s == WEAK:
            weak.append(f"requirement {r}: WEAK")
        elif s != CERTIFIED:
            fail.append(f"requirement {r}: unknown status {s!r}")
    if fail:
        return NOT_CERTIFIED, fail + not_run + weak
    if not_run:
        return NOT_RUN, not_run + weak
    if weak:
        return WEAK, weak
    return CERTIFIED, []
