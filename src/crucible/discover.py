"""Feature-opportunity discovery: deterministic detectors over `crucible.intel` facts.

No model is called. Each detector is a generic pattern (not specific to one repository):

  D1 dead-end-state      an enum state that methods enter but nothing ever leaves, where the
                         entering verb is not a natural completion (return/close/complete...)
  D2 unenforced-query    a read-only query on the service that no mutator consults, so the
                         condition it computes is never enforced
  D3 cascade-consistency a mutator that disables/removes an entity that other records refer to,
                         without looking at those records
  D4 contention-workflow a mutator that fails when a resource is unavailable, with no queue or
                         reservation workflow anywhere in the code
  D5 non-idempotent      a mutator whose repeat call raises InvalidState-style errors (retry
                         safety)

Each candidate carries source references, the existing functionality it builds on, the
behaviours it would add, and eight scores (1-5) computed from the evidence with the reason
for each score. Rejection rules run after scoring. The recommendation is the highest total
among non-rejected candidates; ties break on independent testability, then edge-case
richness. A human must approve a candidate before a contract is generated
(`record_approval`)."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from crucible import intel as I

COMPLETION_VERBS = ("return", "close", "complete", "finish", "resolve", "settle", "archive", "cancel")
DISABLE_VERBS = ("deactivate", "disable", "delete", "remove", "suspend", "close", "archive")
CRITERIA = ("practical_relevance", "novel_behaviour", "repository_fit", "feasibility",
            "independent_testability", "edge_case_richness", "regression_risk", "evaluation_value")


def _verb(qual: str) -> str:
    return qual.split(".")[-1].split("_")[0]


def _code_mentions(intel: dict, words: tuple[str, ...]) -> list[str]:
    hits = []
    for m in intel["modules"]:
        if "tests" in m["path"].split("/"):
            continue
        names = [f["qualname"] for f in m["functions"]] + [c["name"] for c in m["classes"]] + list(m["constants"])
        for n in names:
            if any(w in n.lower() for w in words):
                hits.append(f'{m["path"]}:{n}')
    return hits


def _score(**kw) -> dict:
    return {k: {"score": v[0], "why": v[1]} for k, v in kw.items()}


def detect(intel: dict) -> list[dict]:
    v, fx = intel["views"], I.func_index(intel)
    tested = set(v["tests"]["service_methods_exercised"])
    out: list[dict] = []

    # D1 dead-end state
    for sm in v["state_machines"]:
        for st in sm["states"]:
            enters = sm["entered_by"].get(st, [])
            leaves = [q for q in sm["guarded_by"].get(st, []) if any(a != f'{sm["enum"]}.{st}' for a in fx[q]["enum_assigns"])]
            if not enters or leaves:
                continue
            natural = all(_verb(q) in COMPLETION_VERBS for q in enters)
            guards = sorted({q for qs in sm["guarded_by"].values() for q in qs})
            out.append({
                "detector": "D1", "kind": "state-transition",
                "title": f"Recovery transition out of {sm['enum']}.{st}",
                "summary": f"{sm['enum']}.{st} is entered by {', '.join(enters)} but no operation ever leaves it. "
                           f"Add an operation that moves a {st} record back to a live state, restoring every "
                           f"side effect the entering operation changed, with the same permission and audit rules.",
                "refs": [sm["ref"]] + [fx[q]["ref"] for q in enters],
                "builds_on": enters + guards,
                "adds": ["new state transition", "permission check", "side-effect reversal", "audit event", "invalid-state errors"],
                "natural_terminal": natural,
                "evidence": {"entered_by": enters, "leaving_methods": leaves, "guards": guards},
            })

    # D2 unenforced query
    mut = v["mutators"]
    for q in v["queries"]:
        users = [m for m in mut if q.split(".")[-1] in {c.split(".")[-1] for c in fx[m]["calls"]}]
        if users:
            continue
        subj = fx[q]["args"][1] if len(fx[q]["args"]) > 1 else ""
        # gates: mutators that create a new obligation (insert_*) or extend one (write a due/renewal
        # field) and do not resolve one (assign a terminal state)
        gated = [m for m in mut if (any(c.split(".")[-1].startswith("insert_") for c in fx[m]["calls"])
                                    or any(w.split(".")[-1] in ("due_on", "renewals", "expires_on") for w in fx[m]["attr_writes"]))
                 and not fx[m]["enum_assigns"]]
        if not subj or not gated:
            continue  # a parameterless aggregate (e.g. subtotal(self)) or nothing to gate is not a rule
        out.append({
            "detector": "D2", "kind": "business-rule",
            "title": f"Enforce {q.split('.')[-1]} as a precondition",
            "summary": f"{q} computes a condition per {subj or 'subject'} but no mutator consults it. Make the "
                       f"mutators that start new obligations ({', '.join(m.split('.')[-1] for m in gated[:3])}) refuse "
                       f"while the condition holds, with a dedicated error, while operations that resolve it stay allowed.",
            "refs": [fx[q]["ref"]] + [fx[m]["ref"] for m in gated],
            "builds_on": [q] + gated,
            "adds": ["new precondition", "boundary on dates/thresholds", "error type", "interaction with existing limits"],
            "evidence": {"query": q, "uncalled_by": mut, "candidate_gates": gated, "query_tested": q.split(".")[-1] in tested},
        })

    # D3 cascade consistency
    for m in mut:
        if _verb(m) not in DISABLE_VERBS:
            continue
        related_queries = [c for c in fx[m]["calls"] if re.search(r"(loans|items|orders)_for_|_for_(member|user|account)", c)]
        if related_queries:
            continue
        if "_" not in m.split(".")[-1]:
            continue  # bare verb (remove, delete): no entity named, so no cascade to define
        ent = m.split(".")[-1].split("_", 1)[-1]
        refs_tables = [c for c in fx if re.search(rf"_for_{ent}$", c.split(".")[-1])]
        out.append({
            "detector": "D3", "kind": "data-consistency",
            "title": f"{m.split('.')[-1]} must account for the {ent}'s open records",
            "summary": f"{m} changes a {ent} without looking at records that reference it "
                       f"({', '.join(r.split('.')[-1] for r in refs_tables) or 'none indexed'}). Define what happens to "
                       f"open records: refuse with a clear error unless an explicit option resolves them.",
            "refs": [fx[m]["ref"]] + [fx[r]["ref"] for r in refs_tables],
            "builds_on": [m] + refs_tables,
            "adds": ["consistency precondition", "optional cascade", "error type"],
            "evidence": {"mutator": m, "related_queries_available": refs_tables},
        })

    # D4 contention workflow
    queue_words = ("hold", "reserv", "queue", "waitlist", "backorder")
    existing = _code_mentions(intel, queue_words)
    for m in mut[:] if not existing else []:
        if any(c["detector"] == "D4" for c in out):
            break
        if "InvalidState" in fx[m]["raises"] and any("available" in w for w in fx[m]["calls"] + fx[m]["attr_writes"]) \
                and not existing:
            out.append({
                "detector": "D4", "kind": "missing-workflow",
                "title": "Reservation queue for unavailable resources",
                "summary": f"{m} fails when the resource is unavailable and there is no way to queue for it. Add "
                           f"holds: place/cancel, FIFO allocation when the resource frees up, expiry.",
                "refs": [fx[m]["ref"]], "builds_on": [m], "existing_similar": existing,
                "adds": ["new entity", "new table", "queue ordering", "allocation on return", "expiry", "permissions"],
                "evidence": {"mutator": m},
            })

    # D5 non-idempotent mutators
    for m in mut:
        f = fx[m]
        if f["enum_guards"] and "InvalidState" in f["raises"] and f["enum_assigns"]:
            out.append({
                "detector": "D5", "kind": "idempotency",
                "title": f"Idempotent {m.split('.')[-1]}",
                "summary": f"Repeating {m} raises InvalidState. Make a repeat with the same arguments a no-op returning "
                           f"the existing result, without a duplicate audit event.",
                "refs": [f["ref"]], "builds_on": [m],
                "adds": ["repeat detection", "no duplicate side effects"],
                "evidence": {"mutator": m, "assigns": f["enum_assigns"]},
            })
    return out


def score(c: dict, intel: dict) -> dict:
    v = intel["views"]
    tested = set(v["tests"]["service_methods_exercised"])
    n_adds, n_base = len(c["adds"]), len(c["builds_on"])
    touches_tested = sum(1 for b in c["builds_on"] if b.split(".")[-1] in tested)
    k = c["detector"]
    s = _score(
        practical_relevance=({"D1": 4, "D2": 5, "D3": 4, "D4": 4, "D5": 3}[k],
                             "enforcing an existing computed condition is a common real request" if k == "D2" else
                             "recovering records from a dead-end state is routine maintenance" if k == "D1" else
                             "orphaned open records after disabling an entity is a frequent bug class" if k == "D3" else
                             "queues for scarce resources are common" if k == "D4" else "retry safety"),
        novel_behaviour=(min(5, 1 + n_adds), f"{n_adds} new behaviours: {', '.join(c['adds'])}"),
        repository_fit=(min(5, 1 + n_base), f"builds on {n_base} existing operations"),
        feasibility=(2 if n_adds >= 6 else 4 if n_adds >= 4 else 5,
                     "needs a new entity, table and allocation logic" if n_adds >= 6 else "fits inside the existing service"),
        independent_testability=(5 if k in ("D1", "D2", "D3") else 3,
                                 "deterministic: explicit date argument and in-memory repository" if k != "D4"
                                 else "testable but ordering/expiry need many fixtures"),
        edge_case_richness=({"D1": 4, "D2": 5, "D3": 4, "D4": 5, "D5": 2}[k],
                            "date boundary (due vs today), interaction with the active-loan cap, permissions"
                            if k == "D2" else "state guards, permissions, side-effect reversal" if k == "D1"
                            else "with/without open records, option flag, permissions" if k == "D3"
                            else "FIFO, cancel, expiry, concurrency" if k == "D4" else "repeat only"),
        regression_risk=(5 - min(3, touches_tested), f"touches {touches_tested} tested operations "
                                                      "(higher score = lower regression risk)"),
        evaluation_value=({"D1": 4, "D2": 5, "D3": 4, "D4": 3, "D5": 2}[k],
                          "small, crisp spec whose wrong twins (off-by-one date, wrong error, missing gate) are realistic"
                          if k == "D2" else "several independent requirements that twins can violate one at a time"),
    )
    return s


def reject_reasons(c: dict, intel: dict) -> list[str]:
    r = []
    if c.get("natural_terminal"):
        r.append("the state is a natural completion (entered by a completion verb); reopening it is not a meaningful feature")
    if c["detector"] == "D5":
        r.append("changes the error contract of an existing operation; ambiguous whether callers rely on the error")
    if c["detector"] == "D4" and len(c["adds"]) >= 6:
        r.append("excessively broad for one task (new entity, table, ordering, allocation and expiry)")
    if c.get("existing_similar"):
        r.append(f"similar functionality already exists: {c['existing_similar'][:3]}")
    return r


class ManualCandidateError(ValueError):
    pass


def check_manual(c: dict, intel: dict) -> None:
    """A manual candidate (written by a human or a labelled scripted session when the detectors
    find too little in an unfamiliar repository) must carry the same evidence as a detected one:
    source refs into analysed modules, all criteria scored 1-5 with a reason, and an author label."""
    for k in ("title", "summary", "refs", "adds", "scores", "author"):
        if not c.get(k):
            raise ManualCandidateError(f"manual candidate missing {k!r}")
    paths = {m["path"] for m in intel["modules"]}
    for ref in c["refs"]:
        path, _, line = ref.partition(":")
        if path not in paths or not (line.split() and line.split()[0].isdigit()):
            raise ManualCandidateError(f"ref {ref!r} does not point at an analysed module line")
    if set(c["scores"]) != set(CRITERIA):
        raise ManualCandidateError(f"scores must cover exactly {CRITERIA}")
    for k, v in c["scores"].items():
        if not (isinstance(v.get("score"), int) and 1 <= v["score"] <= 5 and v.get("why")):
            raise ManualCandidateError(f"criterion {k}: score 1-5 with a reason required")


def discover(intel: dict, manual: list[dict] | None = None) -> dict:
    """Detected candidates first (ids F1..), then manual ones (ids M1..), all ranked together.
    Manual candidates keep their own scores and are labelled; they still pass the rejection rules
    and still need a recorded human approval."""
    cands = detect(intel)
    for i, c in enumerate(cands):
        c["id"] = f"F{i + 1}"
        c["scores"] = score(c, intel)
        c["total"] = sum(x["score"] for x in c["scores"].values())
        c["rejected"] = reject_reasons(c, intel)
    for i, m in enumerate(manual or []):
        check_manual(m, intel)
        c = {"detector": "manual", "kind": m.get("kind", "manual"), "builds_on": m.get("builds_on", []),
             "evidence": m.get("evidence", {}), **m, "id": f"M{i + 1}"}
        c["total"] = sum(x["score"] for x in c["scores"].values())
        c["rejected"] = reject_reasons(c, intel)
        cands.append(c)
    live = [c for c in cands if not c["rejected"]]
    live.sort(key=lambda c: (-c["total"], -c["scores"]["independent_testability"]["score"],
                             -c["scores"]["edge_case_richness"]["score"]))
    rec = live[0]["id"] if live else None
    doc = {"schema": "crucible-discovery/1", "intel_sha256": intel["intel_sha256"], "criteria": CRITERIA,
           "candidates": cands, "ranking": [c["id"] for c in live], "recommended": rec,
           "recommendation_reason": (f"{rec}: highest total ({live[0]['total']}/40) among non-rejected candidates; "
                                     + "; ".join(f"{k} {v['score']}: {v['why']}" for k, v in live[0]["scores"].items()))
           if live else "no candidate survived rejection",
           "approval_required": True, "generated_by": "deterministic detectors D1-D5 (no model)"
           + (f" + {len(manual)} labelled manual candidate(s)" if manual else "")}
    doc["discovery_sha256"] = hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()
    return doc


def record_approval(path: Path, discovery: dict, candidate: str, approver: str, quote: str) -> dict:
    """Append a human approval of one candidate to a hash-chained JSONL log."""
    path = Path(path)
    prev = "0" * 64
    if path.exists() and path.read_text().strip():
        prev = json.loads(path.read_text().strip().splitlines()[-1])["entry_sha256"]
    if candidate not in {c["id"] for c in discovery["candidates"]}:
        raise ValueError(f"unknown candidate {candidate}")
    e = {"discovery_sha256": discovery["discovery_sha256"], "candidate": candidate, "approver": approver,
         "quote": quote, "prev": prev}
    e["entry_sha256"] = hashlib.sha256(json.dumps(e, sort_keys=True).encode()).hexdigest()
    with path.open("a") as f:
        f.write(json.dumps(e, sort_keys=True) + "\n")
    return e


def approved(path: Path, discovery: dict) -> str | None:
    if not Path(path).exists():
        return None
    for line in reversed(Path(path).read_text().strip().splitlines()):
        e = json.loads(line)
        if e["discovery_sha256"] == discovery["discovery_sha256"]:
            return e["candidate"]
    return None


def approvals(path: Path, discovery: dict) -> set[str]:
    """Every candidate a human approved for this exact discovery record. Approving one
    candidate never revokes another."""
    if not Path(path).exists():
        return set()
    return {json.loads(ln)["candidate"] for ln in Path(path).read_text().strip().splitlines()
            if json.loads(ln)["discovery_sha256"] == discovery["discovery_sha256"]}
