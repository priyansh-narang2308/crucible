"""Executable contract: load, deterministic validation, grounding, instruction rendering,
and the review record. No LLM here: these checks are reproducible.

Contract correctness (are the rules/examples right for this repo?) is evidenced by
validation + grounding + review. It is kept separate from *agreement* (the reference
passes the scenarios) and *discrimination* (scenarios reject wrong twins).
"""
from __future__ import annotations

import ast
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import yaml

KINDS = {"computation", "validation-rule", "threshold", "state-transition", "ordering-precedence",
         "interaction", "error-handling", "io-format", "aggregation", "configuration"}
SCENARIO_KINDS = {"positive", "negative", "boundary"}


def load(path: str | Path) -> dict:
    return expand_setup(yaml.safe_load(Path(path).read_text()))


def expand_setup(c: dict) -> dict:
    """A contract may declare shared `setup` steps (Phase D). They are prepended to every
    scenario, marked `_setup: true`, so the verifier runs them per scenario and the instruction
    shows them once. Idempotent; contracts without `setup` are unchanged."""
    setup = c.get("setup") or []
    if not setup:
        return c
    for sc in c.get("scenarios", []):
        if not any(st.get("_setup") for st in sc.get("steps", [])):
            sc["steps"] = [{**st, "_setup": True} for st in setup] + list(sc.get("steps", []))
    return c


def sha256_of(contract: dict) -> str:
    return hashlib.sha256(json.dumps(contract, sort_keys=True).encode()).hexdigest()


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _observe_keys(sc) -> list[str]:
    return [s["observe"] for s in sc.get("steps", []) if s.get("observe")]


def validate(c: dict) -> Report:
    r = Report()
    reqs = {q["id"]: q for q in c.get("requirements", [])}
    if len(reqs) != len(c.get("requirements", [])):
        r.errors.append("duplicate requirement ids")
    if not c.get("non_goals"):
        r.errors.append("non_goals must be non-empty (guards against over-specification)")
    ifaces = c.get("interfaces", [])
    methods = {i["symbol"].split(":")[1].split(".")[-1] for i in ifaces}
    modattrs = {i["symbol"] for i in ifaces}
    for q in reqs.values():
        if q.get("kind") not in KINDS:
            r.errors.append(f"{q['id']}: kind {q.get('kind')!r} not in taxonomy")
        if not str(q.get("rule", "")).strip():
            r.errors.append(f"{q['id']}: empty rule")
    seen = set()
    by_req: dict[str, list[dict]] = {q: [] for q in reqs}
    for sc in c.get("scenarios", []):
        sid = sc.get("id")
        if sid in seen:
            r.errors.append(f"duplicate scenario id {sid}")
        seen.add(sid)
        if sc.get("visibility") not in ("public", "private"):
            r.errors.append(f"{sid}: visibility must be public|private")
        if sc.get("kind") not in SCENARIO_KINDS:
            r.errors.append(f"{sid}: kind must be positive|negative|boundary")
        tags = sc.get("req") or []
        if not tags or any(t not in reqs for t in tags):
            r.errors.append(f"{sid}: req tags {tags} must name existing requirements")
        for t in tags:
            by_req.setdefault(t, []).append(sc)
        obs = _observe_keys(sc)
        if len(obs) != len(set(obs)):
            r.errors.append(f"{sid}: duplicate observe keys")
        exp = sc.get("expect") or {}
        if not exp:
            r.errors.append(f"{sid}: no expectations")
        for k, v in exp.items():
            if k not in obs:
                r.errors.append(f"{sid}: expectation {k!r} has no observing step")
            if not (isinstance(v, dict) and (set(v) == {"value"} or set(v) == {"exc"})):
                r.errors.append(f"{sid}: expectation {k!r} must be {{value: ...}} or {{exc: ...}}")
        for st in sc.get("steps", []):
            call = st.get("call", "")
            if call.startswith("$"):
                meth = call.split(".")[-1]
                if "." in call and meth not in methods:
                    r.errors.append(f"{sid}: method {meth!r} is not a declared interface")
            elif call not in modattrs:
                r.errors.append(f"{sid}: call target {call!r} is not a declared interface")
    for q, scs in by_req.items():
        pub = [s for s in scs if s.get("visibility") == "public"]
        if not any(s["kind"] == "positive" for s in pub):
            r.errors.append(f"{q}: needs >=1 public positive example")
        if not any(s["kind"] == "negative" for s in pub):
            r.errors.append(f"{q}: needs >=1 public negative example")
        if not any(s["kind"] == "boundary" for s in scs):
            r.errors.append(f"{q}: needs >=1 explicit boundary example")
        if not any(s.get("visibility") == "private" for s in scs):
            r.errors.append(f"{q}: needs >=1 private scenario (beyond the published examples)")
        for s in scs:
            if s["kind"] == "boundary" and not s.get("note"):
                r.warnings.append(f"{s['id']}: boundary example without a note explaining the boundary")
    return r


def _module_symbols(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    out = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(node.name)
            if isinstance(node, ast.ClassDef):
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        out.add(f"{node.name}.{sub.name}")
        elif isinstance(node, ast.Assign):
            out.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return out


def grounding(c: dict, repo: Path) -> Report:
    """Every 'existing' interface must exist at the base commit; every 'new' one must not."""
    r = Report()
    for i in c.get("interfaces", []):
        mod, _, attr = i["symbol"].partition(":")
        f = repo / (mod.replace(".", "/") + ".py")
        syms = _module_symbols(f) if f.exists() else set()
        exists = attr in syms
        if i["status"] == "stdlib":
            continue
        if i["status"] == "existing" and not exists:
            r.errors.append(f"interface {i['symbol']} declared existing but not found in repo")
        if i["status"] == "new" and exists:
            r.errors.append(f"interface {i['symbol']} declared new but already exists in repo")
    return r


# ------------------------------------------------------------------ rendering
def _lit(v) -> str:
    if isinstance(v, dict) and set(v) == {"$decimal"}:
        return f'Decimal("{v["$decimal"]}")'
    if isinstance(v, dict) and set(v) == {"$var"}:
        return v["$var"]
    return repr(v)


def render_scenario(sc: dict) -> str:
    lines = []
    for st in sc["steps"]:
        if st.get("_setup"):
            continue
        call = st["call"]
        fn = call[1:] if call.startswith("$") else call.split(":")[1]
        args = ", ".join([_lit(a) for a in st.get("args", [])] +
                         [f"{k}={_lit(v)}" for k, v in st.get("kwargs", {}).items()])
        expr = f"{fn}({args})"
        exp = (sc.get("expect") or {}).get(st.get("observe")) if st.get("observe") else None
        if st.get("bind"):
            lines.append(f"{st['bind']} = {expr}")
        elif exp and "exc" in exp:
            lines.append(f"{expr}   # raises {exp['exc']}")
        elif exp:
            lines.append(f"{expr}   # == {_lit(exp['value'])}")
        else:
            lines.append(expr)
    return "\n".join(lines)


def render_instruction(c: dict) -> str:
    out = [f"# Task: {c['summary']}", "",
           "Implement the feature below in the repository at `/app`. Your changes to `/app` are graded "
           "as a diff against the starting commit. Hidden tests check every rule, including cases "
           "beyond the examples shown here.", "", "## Interfaces", ""]
    for i in c["interfaces"]:
        sig = f" — `{i['signature']}`" if i.get("signature") else ""
        out.append(f"- `{i['symbol']}` ({i['status']}){sig}")
    if c.get("setup"):
        out += ["", "## Shared setup (runs before every example)", "", "```python",
                render_scenario({"steps": [{k: v for k, v in st.items() if k != "_setup"} for st in c["setup"]],
                                 "expect": {}}), "```"]
    out += ["", "## Rules", ""]
    pub = [s for s in c["scenarios"] if s["visibility"] == "public"]
    for q in c["requirements"]:
        out += [f"### {q['id']} ({q['kind']})", "", q["rule"].strip(), "", "Examples:", ""]
        for s in pub:
            if q["id"] in s["req"]:
                note = f" — {s['note']}" if s.get("note") else ""
                out += [f"Example {s['id']} ({s['kind']}){note}:", "```python", render_scenario(s), "```", ""]
    out += ["## Non-goals", ""] + [f"- {g}" for g in c["non_goals"]]
    return "\n".join(out) + "\n"


def instruction_contains_examples(c: dict, instruction: str) -> list[str]:
    """Every public scenario must appear verbatim in the instruction."""
    return [s["id"] for s in c["scenarios"] if s["visibility"] == "public"
            and render_scenario(s) not in instruction]


# ------------------------------------------------------------- hidden suite split
def hidden_suite(c: dict) -> tuple[dict, dict]:
    """(scenarios.json without expectations, expected.json) for the verifier image."""
    scen = {"scenarios": [{"id": s["id"], "req": s["req"], "steps": s["steps"]} for s in c["scenarios"]]}
    expected = {s["id"]: s["expect"] for s in c["scenarios"]}
    return scen, expected


# --------------------------------------------------------------------- review
def validate_review(c: dict, review: dict) -> Report:
    """Review record: per-public-example verdicts, alternative readings and their
    resolutions, and a log of human interventions. Bound to the contract hash."""
    r = Report()
    if review.get("contract_sha256") != sha256_of(c):
        r.errors.append("review is for a different contract version (hash mismatch)")
    ids = {s["id"] for s in c["scenarios"]}
    verdicts = review.get("verdicts", {})
    for s in c["scenarios"]:
        v = verdicts.get(s["id"])
        if v is None:
            r.errors.append(f"{s['id']}: no reviewer verdict")
        elif v.get("verdict") != "agree":
            r.errors.append(f"{s['id']}: reviewer verdict {v.get('verdict')!r}: {v.get('reason', '')}")
    for alt in review.get("alt_readings", []):
        res = str(alt.get("resolution", ""))
        if res == "ambiguous" or not res:
            r.errors.append(f"{alt.get('req')}: unresolved alternative reading: {alt.get('reading')}")
        elif res.split(":")[0] in ("refuted_by", "added") and res.split(":", 1)[1] not in ids:
            r.errors.append(f"{alt.get('req')}: resolution cites unknown scenario {res}")
    if not review.get("alt_readings"):
        r.warnings.append("no alternative readings recorded")
    for h in review.get("human", []):
        if not all(k in h for k in ("who", "when", "action")):
            r.errors.append("human intervention entry missing who/when/action")
    return r


# ------------------------------------------------------------ Phase D extended schema
D_REQUIRED = ("contract_id", "contract_version", "provenance", "feature", "requirements", "invariants",
              "non_goals", "regression_obligations", "scenarios")
D_PROVENANCE = ("intel_sha256", "discovery_sha256", "candidate", "approval_entry_sha256")


def _body(sc: dict) -> str:
    return json.dumps([{k: v for k, v in st.items() if k not in ("observe", "_setup")}
                       for st in sc["steps"] if not st.get("_setup")], sort_keys=True)


def witnesses(c: dict) -> dict[str, dict[str, list[str]]]:
    """Requirement -> {public, private, positive, negative, boundary} -> scenario ids."""
    w = {q["id"]: {"public": [], "private": [], "positive": [], "negative": [], "boundary": []} for q in c["requirements"]}
    for s in c["scenarios"]:
        for r in s["req"]:
            w[r][s["visibility"]].append(s["id"])
            w[r][s["kind"]].append(s["id"])
    return w


def validate_extended(c: dict, *, intel_sha256: str | None = None, discovery: dict | None = None,
                      approved_candidate: str | None = None) -> Report:
    """Deterministic Phase D checks on top of `validate` (never a model judgement):
    required sections; provenance bound to the analysed snapshot, the discovery record and the
    human approval; error names declared as interfaces; every requirement witnessed; and
    contradiction / ambiguity detection."""
    r = validate(c)
    for k in D_REQUIRED:
        if not c.get(k):
            r.errors.append(f"missing section {k!r}")
    prov = c.get("provenance") or {}
    for k in D_PROVENANCE:
        if not prov.get(k):
            r.errors.append(f"provenance.{k} missing")
    if intel_sha256 and prov.get("intel_sha256") != intel_sha256:
        r.errors.append("provenance.intel_sha256 does not match the analysed repository snapshot (stale contract)")
    if discovery is not None and prov.get("discovery_sha256") != discovery.get("discovery_sha256"):
        r.errors.append("provenance.discovery_sha256 does not match the discovery record")
    if approved_candidate is not None and prov.get("candidate") != approved_candidate:
        r.errors.append(f"contract is for candidate {prov.get('candidate')} but the approved candidate is {approved_candidate}")
    if approved_candidate is None and discovery is not None:
        r.errors.append("no human approval recorded for this discovery: contract generation is not allowed")
    declared = {i["symbol"].split(":")[1].split(".")[-1] for i in c.get("interfaces", [])}
    for q in c.get("requirements", []):
        for e in (q.get("errors") or {}):
            if e not in declared and e not in ("NotFound", "PermissionDenied", "InvalidState"):
                r.errors.append(f"{q['id']}: error {e} is not a declared interface")
        for k in ("rule",):
            if len(str(q.get(k, "")).split()) < 8:
                r.errors.append(f"{q['id']}: rule too short to be normative")
    # contradictions: identical step sequences with different expectations
    seen: dict[str, tuple[str, dict]] = {}
    for s in c["scenarios"]:
        b = _body(s)
        exp = {st["observe"]: s["expect"].get(st["observe"]) for st in s["steps"] if st.get("observe")}
        if b in seen and seen[b][1] != exp:
            r.errors.append(f"contradiction: {seen[b][0]} and {s['id']} run identical steps but expect different results")
        seen.setdefault(b, (s["id"], exp))
    # ambiguity: comparison words in a rule need a boundary witness for that requirement
    w = witnesses(c)
    for q in c["requirements"]:
        rule = q["rule"].lower()
        if any(x in rule for x in ("before", "after", "at least", "at most", "more than", "less than", "greater", "threshold")):
            if not w[q["id"]]["boundary"]:
                r.errors.append(f"{q['id']}: comparison in the rule but no boundary scenario pins the interpretation")
            if not any(x in rule for x in ("strictly", "inclusive", "or equal", "at least", "at most", "not overdue")):
                r.warnings.append(f"{q['id']}: comparison without an explicit strict/inclusive qualifier")
        if q["kind"] == "ordering-precedence" and len(w[q["id"]]["negative"] + w[q["id"]]["positive"]) < 3:
            r.errors.append(f"{q['id']}: an ordering rule needs >=3 witnesses (one per adjacent pair)")
    return r
