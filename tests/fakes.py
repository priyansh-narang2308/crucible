"""SYNTHETIC test doubles for Docker-free tests of certification logic.

FakeJudge returns verifier-shaped results computed from a rule table, not from running code.
It exists to test decision logic (gates, holdout, repair bookkeeping) deterministically; every
behaviour it simulates is also exercised against the real Docker verifier in tests/security,
tests/repair/test_repair_docker.py and tests/e2e.
"""
from __future__ import annotations

import hashlib
from typing import Callable


class FakeJudge:
    kind = "fake"

    def __init__(self, contract: dict, failing: Callable[[str | None, dict], set[str]],
                 trust: str = "isolated_targetable", invalid: Callable[[str | None], str | None] | None = None):
        self.contract, self.failing, self.trust, self.invalid = contract, failing, trust, invalid
        self.calls = 0
        h = hashlib.sha256(repr(sorted(s["id"] for s in contract["scenarios"])).encode()).hexdigest()[:12]
        self.image_id = f"fake:{h}"

    def __call__(self, patch: str | None):
        self.calls += 1
        scen_meta = {s["id"]: s for s in self.contract["scenarios"]}
        why = self.invalid(patch) if self.invalid else None
        if why == "timeout":
            detail = {"feature": {"run": {"timed_out": True}, "scenarios": {}},
                      "regression": {"tests": {}, "trust_level": self.trust}}
            return {"reward": 0, "patch_ok": 1, "export_ok": 1, "tamper": 0}, detail
        if why == "patch":
            return {"reward": 0, "patch_ok": 0, "export_ok": 1, "tamper": 0}, {}
        fail = set(scen_meta) if patch is None else set(self.failing(patch, scen_meta))
        scen = {sid: {"pass": sid not in fail, "why": "ok" if sid not in fail else "value mismatch",
                      "req": list(s["req"])} for sid, s in scen_meta.items()}
        detail = {"feature": {"run": {"timed_out": False}, "scenarios": scen},
                  "regression": {"tests": {"tests/test_cart.py::test_x": True}, "mode": "fake",
                                 "trust_level": self.trust}}
        reward = {"reward": int(not fail), "patch_ok": 1, "export_ok": 1, "tamper": 0}
        return reward, detail
