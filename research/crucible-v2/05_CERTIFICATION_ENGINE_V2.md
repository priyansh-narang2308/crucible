# 05 — Certification Engine V2

## What changed from V1

V1 had 10 gates (G0–G9). V2 has **four certification stages plus one packaging check**. Every stage outputs evidence and one verdict per requirement. There is no aggregate score.

| V2 stage | Replaces V1 | Question it answers |
|---|---|---|
| **S0 Contract** (A + B) | G0 ambiguity lint, G7 traceability | Is the task's specification decided by concrete examples, and reviewed by someone other than its author? |
| **S1 Solvability and baseline** | G1, G2, G3, G4 | Does the reference pass, does doing nothing fail, and do existing tests still pass? |
| **S2 Requirement witnesses** (C) | G5 (part), RKR | For each requirement, do the tests reject a *validated* wrong implementation of *that* requirement? |
| **S3 Held-out adequacy** (D) and **regression evidence** (E) | G5 (MS), G6 | Do the frozen tests reject wrong implementations they never saw, and which existing behaviour is protected, by what evidence? |
| **P Packaging check** | G0 lint, G9 leakage | Is the Harbor package lint-clean, leak-free and hardened? |

G8 (an independent agent solves the task) becomes **advisory benchmark evidence** (`08`), not a gate.

**Statuses:**
- Each requirement ends as `CERTIFIED`, `WEAK` (with a stated reason) or `REJECTED`.
- A task is shipped only if every requirement is `CERTIFIED`, or the user explicitly allows `WEAK` with disclosure.
- Each stage can also return `INCONCLUSIVE` (infrastructure or timeout). This always means "rerun or reject", and never counts as passing.

---

## A. Executable contract (independently reviewed)

**Format:** `contract.yaml`. A JSON-Schema-validated file, stored with its sha256.

```yaml
contract_version: 1
task_id: shop-discount-codes
base_commit: 3f2a…                     # supplied repo sha
summary: Add discount codes with eligibility rules and spending thresholds.
non_goals:
  - Persisting codes to a database
  - Changing currency handling
interfaces:                            # public surface the tests may use
  - id: I1
    symbol: shop.cart.Cart.apply_code
    signature: "apply_code(self, code: str) -> None"
    raises: [shop.errors.InvalidCode, shop.errors.IneligibleCode]
  - id: I2
    symbol: shop.cart.Cart.total
    signature: "total(self) -> Decimal"
state:
  model: stateful                      # stateless | stateful
  entities: [Cart.items, Cart.applied_codes]
requirements:
  - id: R1
    kind: validation-rule               # taxonomy in §F
    rule: "Unknown codes raise InvalidCode and leave the cart unchanged."
    preconditions: ["cart has ≥1 item"]
    postconditions: ["applied_codes unchanged", "total() unchanged"]
    examples:
      positive:  [{given: {items: [[A,1,"10.00"]]}, call: "apply_code('SAVE10')", expect: {total: "9.00"}}]
      negative:  [{given: {items: [[A,1,"10.00"]]}, call: "apply_code('NOPE')", expect: {raises: InvalidCode, total: "10.00"}}]
      boundary:  [{given: {items: [[A,1,"10.00"]]}, call: "apply_code('save10')", expect: {raises: InvalidCode}, note: "codes are case-sensitive"}]
  - id: R2
    kind: threshold
    rule: "SPEND50 applies 15% off only when pre-discount subtotal >= 50.00."
    examples:
      boundary:  [{subtotal: "50.00", expect_total: "42.50"}, {subtotal: "49.99", expect: {raises: IneligibleCode}}]
  - id: R3
    kind: interaction
    rule: "At most one code per cart; applying a second replaces the first."
    examples: …
invariants:
  - id: INV1
    text: "total() >= 0"
    property: "for all carts and code sequences, cart.total() >= 0"   # hypothesis-testable
decision_tables:                       # optional, for interacting rules
  - id: DT1
    inputs: [code, subtotal_band]
    rows: …
regression_obligations:                # see §E
  - id: G1
    provenance: existing-test
    ref: tests/test_cart.py::test_total_with_tax
  - id: G2
    provenance: documented
    ref: "README.md#taxes — 'tax is computed after discounts'"
scenarios:                             # per-requirement, used to create witnesses
  R1: [S1a, S1b]
  R2: [S2a, S2b, S2c]
```

**Rules enforced by a deterministic validator (no LLM):**
1. Every requirement has at least one positive, one negative and one **boundary** example, each with concrete values. A boundary example is waived only when the reviewer justifies it in writing.
2. Every symbol in `interfaces` either exists at `base_commit` (extension point) or is new; the validator records which. Every symbol in examples appears in `interfaces`.
3. `kind` is taken from the taxonomy (§F).
4. Every requirement is used by at least one scenario. Every invariant is either property-testable (`property:` present) or marked prose-only and excluded from evidence.
5. The `non_goals` list is not empty. It prevents the over-specification failure (a test that rejects legitimate solutions).

**Who writes it and who reviews it:**
- **Author:** one strong model (Sonnet 5.5 or Opus 5.5), given:
  - the repo profile;
  - an extension-point map (public API, module graph, existing tests);
  - a *feature seed*: a short idea from a seed list or from an LLM, filtered for testability.
- **Alternative-reading probe:** a *different* model family member (Haiku 5.5 or Sonnet, but never the author's configuration) receives only `contract.yaml` and is asked: "For each rule, list other readings a competent engineer could take; for each, give an input on which they differ." Each alternative reading must either:
  - (a) be refuted by an existing example (the validator executes this check against the reference once it exists), or
  - (b) cause a new example to be added (repair), or
  - (c) mark the requirement `AMBIGUOUS`, after which it is repaired once and otherwise dropped.
- **Independent review:** a reviewer model, without the author's conversation, checks every example *value* against the rule text and the existing code (for example, the tax order) and outputs `agree` or `disagree` with a reason. **Human spot-check:** the team reviews a fixed random sample (≥ 20% of tasks, seeded) and records the outcome in `evidence/review.json`. Any human edit is logged in `MANUAL_INTERVENTIONS.md`, as the rules require.
- **Limitation (stated):** reviewer and author are both LLMs and may share blind spots. Only the human sample and the holdout (§D) are outside that loop.

**Property-based and decision-table tests** are used where they fit:
- `invariants` with `property:` become Hypothesis tests with a fixed seed and a capped number of examples;
- `decision_tables` become parametrised tests, one case per row.

They are optional per task and never required.

**Instruction generation:** `instruction.md` is rendered *from* the contract and contains:
- the summary;
- the interface signatures;
- the rules;
- **every example, verbatim**;
- the non-goals;
- the sentence "Your changes in /app are graded as a diff against the starting commit."

Hidden tests may only assert behaviour that a rule or example states. This is enforced by the trace in §C.

## B. Information-flow policy

The policy is enforced by the orchestrator. Every LLM call records its `role` and the hashes of the inputs it received, in `ledger.jsonl`.

| Role | May see | Must not see |
|---|---|---|
| Contract author | repo profile, extension map, seed | — (first step) |
| Alt-reading probe | contract | reference, tests |
| Contract reviewer | contract, repo source | author transcript, reference, tests |
| Reference implementer | contract, repo | hidden tests, mutants |
| Test author | contract, repo **interfaces only** (signatures and docstrings) | reference patch, mutants (in the first pass) |
| Test repairer | contract, **discovery** survivors (diffs) | **holdout** mutants and near-misses, reference internals beyond the diff of survivors |
| Near-miss generator (discovery) | contract, reference | tests |
| Near-miss / mutant generator (holdout) | contract, reference; **different model or config + procedural operators** | tests, discovery set |
| Evaluated agent (Harbor) | `instruction.md`, repo at the base commit | everything else (separate verifier) |

**What this gives:** artifacts cannot be *fitted* to each other, and leaks can be audited (hashes in the ledger). **What it does not give:** statistical independence (`01` Q2).

**Enforcement test:** a unit test asserts that the prompt built for each role contains none of the forbidden artifacts' hashes or file paths.

## C. Per-requirement witnesses

For each requirement R_i, Crucible keeps a **witness record**:

```json
{
  "req": "R2",
  "positive_witness":  {"test": "test_r2_spend50_at_threshold", "input": "subtotal=50.00", "expected": "42.50", "reference_actual": "42.50"},
  "negative_witness":  {"test": "test_r2_spend50_below_threshold", "input": "subtotal=49.99", "expected": "raises IneligibleCode"},
  "near_misses": [
    {"id": "nm-R2-1", "origin": "discovery:llm:haiku-5-5:seed7", "patch": "near_misses/nm-R2-1.patch",
     "description": "uses > instead of >=",
     "validity": {"imports": true, "passes_other_req_positive_witnesses": true,
                  "violates_contract_example": "R2.boundary[0]", "reviewed": "agree"},
     "result": {"failing_tests": ["test_r2_spend50_at_threshold"], "failing_tests_other_reqs": [],
                "classification": "attributed"}}
  ],
  "status": "CERTIFIED"
}
```

**Validity of a near-miss.** All of the following must hold (from `01` Q4):
1. The patch applies, and the module imports and collects.
2. Running the *other* requirements' positive witnesses and the regression obligations against it passes.
3. On at least one contract example of R_i, executed through a small harness that calls the interface with the example's inputs, its output differs from the example's `expect`. The contract is the oracle, not P_ref.
4. Reviewer judgement `agree` ("the contract forbids this"). Unreviewed near-misses are counted but do not certify.

**Classification of the result:**
- `attributed`: at least one R_i-tagged test fails, and all tests tagged only to other requirements pass. **Only this certifies R_i.**
- `collateral`: R_i tests fail, and other tests fail too.
- `misattributed`: only other requirements' tests fail. This is a defect, so R_i gets repair.
- `survived`: no test fails. Repair.
- `invalid`: failed a validity check. Excluded from all denominators except the "generated" count.

**Requirement status:**

| Status | Condition |
|---|---|
| `CERTIFIED` | At least one valid, reviewed near-miss is `attributed`, the positive witness passes on the reference, and the negative witness fails on the base |
| `WEAK` | Only `collateral` kills, only unreviewed near-misses, or fewer than 2 distinct near-misses. The reason is recorded |
| `REJECTED` | Any valid near-miss survives after the repair budget (default 2 rounds), or the requirement is ambiguous |

**Stubs.** Return-default, raise-`NotImplementedError` and no-op implementations of each new interface are always generated procedurally and must be killed. They are cheap insurance against tests that pass vacuously.

## D. Mutation: discovery/holdout split

| | Discovery set | Holdout set |
|---|---|---|
| **Generators** | (1) Procedural AST operators on the *feature diff hunks* of P_ref: relational-operator swap, boundary ±1, constant replacement, boolean negation, return-value replacement, statement deletion, exception swap (operators as in mutmut / cosmic-ray). (2) LLM near-misses, model M_d with seed s_d | (1) A **different** procedural operator subset (arithmetic-operator replacement, argument swap, early return, guard removal, collection operations), with no operator shared with discovery. (2) LLM near-misses from model M_h ≠ M_d (or the same model with a different prompt template and seed), generated **before** test repair starts and sealed (hash recorded) |
| **Used for** | Test repair (at most 2 rounds) | Scored **once**, after the tests are frozen (test-file hash recorded) |
| **Reported** | Yes, labelled "discovery (training)" | **Headline adequacy number** |

**Sealing.**
- The holdout patches are written to `holdout/` and their sha256 values go into the ledger before the test-repair stage starts.
- The repair prompt builder refuses any path under `holdout/`; this is unit-tested.
- The scoring run verifies the hashes.

**Denominators** (per task, per set):

```
generated
├── invalid            (no-apply | no-import | timeout)  → reported, excluded
└── valid
    ├── killed_attributed
    ├── killed_collateral
    ├── survived_distinguished   (a contract example or property separates it from reference → TRUE miss)
    └── unresolved               (no example or probe distinguishes it from reference; NOT called equivalent)
```

**Adequacy, held-out:**

```
killed_attributed / (valid − unresolved)
```

It is always reported next to `unresolved / valid`, so a reader can see how much was set aside. A random sample of `unresolved` mutants (up to 5 per task) is hand-reviewed and the outcome disclosed.

**Execution.** One warm container per task, from the *verifier* image plus the agent image's repo:
- for each mutant: `git apply` → run only the feature tests (plus touched regression tests) with JUnit output → `git checkout -- .`;
- a timeout per mutant equal to 3× the reference run time; a timeout counts as `invalid:timeout` and is never a kill.

As a **fidelity check**, a sample of 3 holdout mutants per task is also run through the *real* Harbor verifier via replay (`07` §4). They must agree with the fast loop, and any disagreement is reported.

## E. Regression evidence by provenance

| Provenance | Source | Enters the reward-bearing hidden suite? | Evidence |
|---|---|---|---|
| `existing-test` | The repo's own tests that pass on the base ×3 (flaky ones are quarantined) and are coverage-linked to the touched modules. If the suite is small, all of it | **Yes** | `baseline.json` with outcomes ×3 and a coverage map |
| `documented` | Behaviour stated in a docstring, README, type hint or comment, quoted with file:line, turned into a test by the test author, and reviewed | **Yes**, if the reviewer agrees the documentation applies | quote + test id |
| `observed-only` | A characterisation of current behaviour on inputs near the change | **No** (advisory only), unless the reviewer marks it "intended" | test + rationale |

**Sabotage (Tier 2).**
- Procedural mutants of **pre-existing** functions inside the feature footprint are applied *on top of* P_ref and scored against the `existing-test` and `documented` sets.
- Results are reported per provenance as "regression sensitivity".
- No threshold blocks shipping. A **low** sensitivity is disclosed in the report, and that disclosure is the honest outcome.

**Bug preservation guard.** If a regression test asserts behaviour the reviewer flags as a likely bug, the test is moved to `observed-only` and the task's report lists it.

## F. Behavioural task profile and cross-execution

**Profile** (computed from the contract and patches, no LLM):

```json
{
  "requirement_kinds": {"validation-rule": 1, "threshold": 1, "interaction": 1},
  "n_requirements": 3, "n_interacting_rules": 2,
  "state_model": "stateful",
  "interfaces_new": ["Cart.apply_code"], "interfaces_extended": ["Cart.total"],
  "existing_features_touched": ["tax", "line-items"],
  "error_contracts": ["InvalidCode", "IneligibleCode"],
  "footprint": {"files": 2, "functions": 4}
}
```

**Kind taxonomy (closed list):**
- `computation`, `validation-rule`, `threshold`, `state-transition`, `ordering-precedence`, `interaction`;
- `error-handling`, `io-format`, `aggregation`, `configuration`.

**Dataset-level variation report:**
- (1) taxonomy coverage: the count of tasks per kind, and per pair of kinds that interact;
- (2) the distribution of interacting-rule counts;
- (3) pairwise profile distance: Jaccard over the kinds, the existing features touched and the interface sets;
- (4) structural footprint distance, as a secondary metric;
- (5) cross-execution, on **compatible pairs only**. Outcomes are `incompatible`, `error`, `assertion-fail` or `pass`.

There is no single "diversity score".

## G. Evidence report schema (`evidence/certificate.json`)

```json
{
  "schema": "crucible.certificate/1",
  "task": "crucible/shop-discount-codes",
  "versions": {"crucible": "0.1.0", "harbor": "0.26.0", "harbor_commit": "3cb62739…", "python": "3.12.x"},
  "inputs": {"base_commit": "…", "contract_sha256": "…", "tests_sha256_frozen": "…", "holdout_sha256": "…"},
  "S0_contract": {"validator": "pass", "alt_readings": 7, "resolved": 6, "added_examples": 2, "ambiguous": 0,
                  "reviewer": {"model": "…", "agree": 11, "disagree": 0}, "human_review": "sampled:agree"},
  "S1_solvability": {"oracle": [1,1], "nop": 0, "f2p_fail_on_base": "12/12", "p2p_pass_on_ref": "148/148",
                     "flaky_quarantined": 1, "invalid_trials": 0},
  "S2_requirements": {"R1": "CERTIFIED", "R2": "CERTIFIED", "R3": "WEAK:collateral-only"},
  "S3_holdout": {"generated": 64, "invalid": 9, "killed_attributed": 41, "killed_collateral": 6,
                 "survived_distinguished": 2, "unresolved": 6,
                 "adequacy_heldout": "41/49", "unresolved_share": "6/55", "harbor_replay_agreement": "3/3"},
  "S3_discovery": {"…": "…"},
  "regression": {"existing-test": 148, "documented": 3, "observed-only(advisory)": 4,
                 "sensitivity": {"existing-test": "17/22", "documented": "3/4"}},
  "packaging": {"lint_findings": 0, "leak_scan": "pass", "artifacts": ["/crucible_out"], "verifier_network": "no-network"},
  "profile": {"…": "…"},
  "cost": {"usd": 0.84, "tokens_in": 512340, "tokens_out": 40211},
  "limitations": ["R3 certified only by collateral kills", "6 unresolved mutants not hand-checked"],
  "verdict": "SHIP_WITH_DISCLOSURE"
}
```

**Verdicts:**
- `SHIP`: all requirements are certified.
- `SHIP_WITH_DISCLOSURE`: some requirements are WEAK, the user allowed it, and the limitations are listed.
- `REJECT`: with the reason.

There is **no numeric score** anywhere. A human-readable `REPORT.md` is rendered from the JSON.

## Stage cost estimate (per task, Tier 1) [EI]

| Stage | LLM calls | Container time |
|---|---|---|
| S0 | 3–5 (author, probe, reviewer, ≤ 1 repair) | ~0 |
| Reference + tests | 2–4 | 1–3 suite runs |
| S1 | 0 | 2 oracle + 1 nop Harbor trials (~2 min with cached images) + 3 baseline runs |
| S2 | 1–2 (near-miss generation) + ≤ 2 repair | ~10–30 feature-test runs |
| S3 | 1 (holdout LLM) | ~50–100 feature-test runs + 3 Harbor replays |

Rough total: **US$0.5–2 per task** at Sonnet pricing with Haiku for probes, and about 10–25 min of wall time. **These figures are to be measured; they are not results.**
