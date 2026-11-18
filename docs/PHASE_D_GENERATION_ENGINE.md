# Phase D: the task generation engine

**Budget: $0.** No paid model or API was called. Every "model role" was either deterministic
code or authored by the Claude Code session and labelled `scripted:claude-code-session`.

## Pipeline

| # | Stage | Module | Output |
|---|---|---|---|
| 1 | Repository intelligence | `crucible.intel` (AST) | `intel.json`: public API, models, exceptions, services, mutators, queries, state machines (entered_by/guarded_by), policy tables, persistence, tests. Every fact carries a `path:line` reference. `intel_sha256` is the cache key |
| 1b | Baseline | `profile.run_baseline` | 3 offline Docker runs; each test classified as stable_pass, flaky or stable_fail |
| 2 | Feature discovery | `crucible.discover` | Detectors D1–D5 (dead-end state, unenforced query, cascade consistency, contention workflow, non-idempotent). 8 criteria scored 1–5, each with a reason. Explicit rejection rules. Recommendation plus `discovery_sha256` |
| 3 | Human approval | `discover.record_approval` | Hash-chained JSONL entry, bound to `discovery_sha256`. Every later stage refuses to run without it |
| 4 | Contract | `contract.validate` + `validate_extended` | Required sections; provenance bound to the snapshot, discovery and approval; declared error interfaces; contradiction detection (same steps, different expectations); boundary scenarios required for comparison rules; ordering rules need ≥3 witnesses |
| 5 | Roles and information flow | `crucible.flow`, `projections` | Each role's prompt is assembled from allowed artifact kinds only. `private_guard` blocks private ids, step lines and expected values |
| 6 | Reference implementation | scripted role | `variants_<F>/reference` overlay |
| 7 | Tests | contract scenarios → verifier DSL | Public and private scenarios. Base must fail, reference must pass |
| 8 | Wrong twins | `crucible.twingen` | Specs are data: (id, target requirement, anchor, replacement, rationale, population). An anchor must match exactly once and the mutation must change the code |
| 8b | Repair | test repairer (scripted) | May only **add** scenarios (tested: the v1 ids are a strict subset of v2). Each addition records which surviving twin it answers |
| 9 | Harbor | `harborx.factory`, `workflow.run_checks` | Package, lint (`--select ALL`), oracle, nop, one job per twin, separate verifier |
| 10 | Certification | `certify` | CERTIFIED / WEAK / NOT_CERTIFIED / NOT_RUN per requirement and gate. No composite score |

Command: `scripts/run_phase_d.py discover | approve | factory`

## Twin classification (unchanged from Phase B, `attribution.classify`)

* **attributed:** only scenarios of the target requirement fail.
* **collateral:** target scenarios fail together with others.
* **misattributed:** only other requirements' scenarios fail.
* **survived:** nothing fails.
* **invalid:** patch, timeout or judge error.

## Honest limits

* Independence is not real. One session wrote the contract, reference, tests and twins, and
  reviewed them. The certificate records this (`review_independence`).
* The twin specs were written by hand, by the same author. They are deterministic and
  reproducible, but not adversarial.
* Discovery detectors are heuristic. They work on lendlib; their behaviour on other code is
  unmeasured.
