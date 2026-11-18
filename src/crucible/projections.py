"""Role-specific contract projections (Phase B1).

Each generation role sees a *projection* of the contract built here, never the raw contract:

  reference_implementer      summary, interfaces, requirement rules, PUBLIC scenarios, non-goals
  twin_generator_discovery   requirement rules + PUBLIC scenarios (plus the reference patch)
  twin_generator_holdout     same as discovery twins
  test_author                summary, interfaces, requirement rules, public scenarios, non-goals
  test_repairer              test-author projection + the current private scenarios (it extends
                             the hidden suite) + discovery survivors; never holdout content

The projection is the first line of defence. The second is `private_guard`, a content
fingerprint of everything private (private scenario ids, the rendered steps unique to private
scenarios, and their expected values). `crucible.flow.assemble` refuses any prompt for a
private-blind role that contains any of it, wherever it came from (contract text, source
pack, instruction, template).
"""
from __future__ import annotations

import json
import re

import yaml

from crucible import contract as C

PRIVATE_BLIND_ROLES = frozenset({"reference_implementer", "twin_generator_discovery",
                                 "twin_generator_holdout", "baseline_generator"})

_REQ_KEYS = ("id", "kind", "rule", "mandatory")


def _reqs(c: dict) -> list[dict]:
    return [{k: q[k] for k in _REQ_KEYS if k in q} for q in c["requirements"]]


def _public(c: dict) -> list[dict]:
    return [s for s in c["scenarios"] if s["visibility"] == "public"]


def _private(c: dict) -> list[dict]:
    return [s for s in c["scenarios"] if s["visibility"] != "public"]


def _dump(d) -> str:
    return yaml.safe_dump(d, sort_keys=False)


def for_reference(c: dict) -> str:
    return _dump({"summary": c["summary"], "interfaces": c["interfaces"], "requirements": _reqs(c),
                  "public_examples": _public(c), "non_goals": c["non_goals"]})


def for_twins(c: dict) -> str:
    return _dump({"requirements": _reqs(c), "public_examples": _public(c)})


def for_test_author(c: dict) -> str:
    return _dump({"summary": c["summary"], "requirements": _reqs(c), "non_goals": c["non_goals"],
                  "scenarios": _public(c)})


def for_repairer(c: dict) -> str:
    """The repairer strengthens the hidden suite, so it may read the existing private scenarios.
    Holdout content is excluded separately by the sealed-set check in crucible.flow."""
    return _dump({"summary": c["summary"], "requirements": _reqs(c), "non_goals": c["non_goals"],
                  "scenarios": c["scenarios"]})


def interfaces(c: dict) -> str:
    return _dump(c["interfaces"])


# ------------------------------------------------------------------ private fingerprint
def _canon(v) -> str:
    return json.dumps(v, sort_keys=True, separators=(",", ":"))


def private_guard(c: dict) -> dict:
    """Fingerprint of private information, for checking a prompt that must not contain it.

    * ids: private scenario ids, matched as whole words.
    * lines: rendered step lines that occur in a private scenario but in no public one
      (shared setup lines such as `c = Cart()` are not secrets).
    * values: canonical JSON and YAML forms of each private scenario's `expect`.
    """
    pub_lines = {ln.strip() for s in _public(c) for ln in C.render_scenario(s).splitlines()}
    lines, ids, values = set(), set(), set()
    for s in _private(c):
        ids.add(s["id"])
        for ln in C.render_scenario(s).splitlines():
            ln = ln.strip()
            # a private line contained in a public line is already public text, not a secret
            if len(ln) >= 12 and ln not in pub_lines and not any(ln in p for p in pub_lines):
                lines.add(ln)
        values.add(_canon(s.get("expect")))
        values.add(yaml.safe_dump(s.get("expect"), sort_keys=False).strip())
        values.add(yaml.safe_dump(s.get("expect"), sort_keys=True, default_flow_style=True).strip())
    pub_values = {_canon(s.get("expect")) for s in _public(c)}
    values = {v for v in values if v not in pub_values and len(v) >= 8}
    return {"ids": sorted(ids), "lines": sorted(lines), "values": sorted(values)}


def private_hits(text: str, guard: dict) -> list[str]:
    hits = [f"private scenario id {i}" for i in guard["ids"] if re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", text)]
    hits += [f"private step line {ln!r}" for ln in guard["lines"] if ln in text]
    hits += ["private expected value" for v in guard["values"] if v in text]
    return hits
