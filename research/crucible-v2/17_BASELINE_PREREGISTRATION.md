# 17 — Baseline experiment: pre-registration (CRUCIBLE V2.1)

**Status:** REGISTERED, NOT RUN. Date: Wed 18 Nov 2026.

This document supersedes `08` §3 where the two differ. §0 lists every difference.

**Execution gate.** No arm may run until both of the following hold:
- an API budget is configured in `crucible/budget.toml`, with `max_usd` written by the team;
- the seed list and acceptance examples are hashed into `experiment/PREREG.jsonl` (§7).

The SHA-256 of this file is recorded in `15_PRE_IMPLEMENTATION_GATE.md` §5. Any later edit to this file must be appended as a dated amendment in §9 and must not change the recorded hash's meaning.

## 0. Changes from V2 (`08` §3) and why

| V2 | V2.1 | Reason |
|---|---|---|
| Baseline gets 1 self-repair round; Crucible gets its full repair loop | **Every arm gets the same repair cap (R = 3 rounds) and the same token budget per task** | Unequal repair limits favour Crucible by construction |
| W items are derived from *each arm's own* reference and graded on that arm | **One common, sealed judging set per seed**, built from a *seed reference* that neither arm sees, against a **fixed seed interface** that both arms must implement | Otherwise FAR is computed over different item sets per arm, so the comparison is confounded |
| One baseline | **B1** (single-model pipeline) and **B2** (B1 plus mutation-guided test strengthening, SWE-ABS-style, with no contract and no per-requirement attribution) | B2 isolates what the contract and attribution add beyond "strengthen tests with mutants" (doc 18) |
| Generation failures "count against yield" | **Intention-to-treat accounting** (§5.3): every attempt is reported; a missing package is never silently dropped | Survivorship would flatter whichever arm fails more |
| Implicit budget | **Hard per-task cap and a global cap**; the run aborts *before* the cap is crossed, and the abort is reported | Repo rule: no spend without a configured budget |

## 1. Units

- **Seed.** A human-written feature description for the supplied repo. Each seed contains:
  - a fixed **public interface**: the new or changed symbols with their signatures, plus the exception types;
  - 3–6 numbered requirements in plain English.
- **N = 12 seeds** (N = 8 if the budget forces it). N is fixed *before* any run, written in `PREREG.jsonl`, and never changed after results are seen.
- **2 dry-run seeds** are used only for plumbing and threshold checks, and are excluded from N.
- **Repeats.** 3 generations per arm per seed. Each repeat uses model sampling seed `k ∈ {1, 2, 3}`, plus the generator RNG seed `hash(seed_id, arm, k)`.

## 2. Arms

All arms share all of the following:
- **Repository context:** the same repo snapshot and the same context pack (file tree, the interface's target modules, and the existing tests touching those modules, capped at the same token count).
- **Model:** Sonnet 5.5 for every generation role in every arm.
- **Token budget per task:** B = 400k input + 60k output tokens, including repairs.
- **Repair cap:** R = 3.
- **Verifier:** the same hardened Harbor 0.26.0 verifier (doc 16), so the comparison isolates the *generation method*, not the sandboxing.
- **Visibility:** no arm sees the acceptance examples, the seed reference or the judging set. This is enforced by `crucible.flow`: `acceptance_examples`, `judging_set` and `holdout_artifact` are in `FORBIDDEN_ALWAYS`, and the content-shingle leak check runs on every prompt.

| Arm | Generation | Tests | Repair loop (≤ R rounds) |
|---|---|---|---|
| **B1** | One structured call produces the instruction, reference patch and hidden tests | Model-written | Oracle-pass, nop-fail and P2P-on-reference failures are fed back |
| **B2** | B1, plus mutation strengthening: procedural mutants of B1's reference using the **discovery** operator set; a surviving mutant is fed back to "add a test that kills it" | Model-written, mutant-strengthened | Same as B1, plus survivors |
| **Crucible** | Contract → review → reference → scenario tests → twins → discovery mutants → attribution → certificate | Scenario form, contract-derived | Same caps; survivors and validator findings are fed back |

The **holdout operator set** (`arith_swap`, `raise_to_pass`, `membership_invert`) is never used inside any arm. That makes it available to the judging set without favouring B2 or Crucible.

## 3. Sealed common judging set (built before any arm runs)

For each seed, the team (humans) produces:
1. **Acceptance examples A_seed:** 3–6 input/output pairs per requirement, including at least one boundary pair. They are written against the fixed interface.
2. **Seed reference R_seed:** a human-written implementation that passes A_seed and the repo's own tests.
3. **Alternative-correct set C_seed:** 2 implementations that are different from R_seed in a way the contract does not forbid (e.g. a different data structure or algorithm) and that still pass A_seed. Required for at least 6 seeds.

The judging set is then generated:
- **W-proc:** procedural mutants of R_seed on its added lines, using the **holdout operators** only.
- **W-llm:** for each requirement, up to 3 near-miss variants of R_seed. They are written by a judge configuration (Sonnet 5.5, judge template, seed recorded) that is used by no arm.
- **Validity labelling (before sealing):**
  - an item is `wrong` only if it **fails at least one acceptance example**;
  - an item that passes all of A_seed is `unresolved`. It is excluded, and the count is reported. No equivalence claim is made.
  - an item that does not apply or import cleanly is `invalid`. It is excluded, and the count is reported.
- **Sealing:** `HoldoutLedger.seal()` writes a `MANIFEST.json` with the SHA-256 of every item and the generator metadata. The ledger records `seal` **before** the first arm event. Scoring runs `authorize_scoring()`, which checks the manifest hash and every file, and allows exactly one score per arm package.

Every W and C item is a patch against the repo base that implements the fixed interface. **The same items are graded against every arm's package**, by Harbor replay (`harbor job regrade` with the item installed as the collected patch; verified working in H7, doc 16).

## 4. Metrics (reported for every arm, including the ones Crucible loses)

| Metric | Definition | Unit of analysis |
|---|---|---|
| **FAR (primary)** | Valid `wrong` items whose reward = 1 under the arm's package ÷ valid `wrong` items | Item, paired by seed |
| **Correct-rejection rate (CRR)** | C_seed items with reward = 0 ÷ C_seed items (over-specification) | Item |
| **Requirement blind rate** | Requirements with at least one accepted `wrong` item that targets it ÷ requirements | Requirement |
| **Reference sanity** | R_seed reward under the arm's package. Expected 1; a 0 means over-specification or interface drift | Seed × repeat |
| **Yield** | Packages passing the arm's own gates ÷ attempts | Attempt |
| **Cost** | USD and tokens per attempt and per shipped package, from the run ledger | Attempt |
| **Wall time** | Per attempt | Attempt |
| **Failure breakdown** | Counts per failure type: budget abort, repair cap reached, oracle fails, nop passes, interface drift, harness error | Attempt |

## 5. Analysis

### 5.1 Primary comparison
- FAR(Crucible) vs FAR(B1), and FAR(Crucible) vs FAR(B2), each paired by seed.
- Report pooled Wilson 95% CIs per arm.
- Report the per-seed paired difference with a bootstrap CI over seeds: 10,000 resamples, bootstrap RNG seed 20261118.
- **The effective N is the number of seeds.** No p-values are reported at N ≤ 12.

### 5.2 Hypotheses (not results)
- **H1:** FAR(Crucible) < FAR(B1).
- **H1b:** FAR(Crucible) < FAR(B2). If this fails, the contract and attribution add no FAR benefit over plain mutation strengthening. That would be reported as the headline.
- **H2:** CRR(Crucible) ≤ CRR(B1). In other words, contract examples do not cause over-specification.
- **H3:** Crucible costs more per shipped package. We report by how much.

### 5.3 Failure and cost accounting (intention to treat)
- Every attempt appears in the results table.
- A failed attempt has no package, so it has no FAR. It is reported in yield and in the failure breakdown, and it **is included in cost**.
- **Sensitivity analysis:** FAR recomputed with each failed attempt replaced by the same arm's worst observed package for that seed. If none exists, the seed is reported as `no package` for that arm.
- **Budget abort:** the run stops before crossing the global cap. Seeds not yet run are reported as `not run (budget)`, and **seed order is randomised in advance** (`PREREG.jsonl`), so an abort cannot select seeds.

### 5.4 Repeat variance
For every metric, report the range across the 3 repeats. A large range is a finding.

## 6. Threats to validity (residual after V2.1)

| Threat | Mitigation | Residual |
|---|---|---|
| The same team writes A_seed, R_seed, C_seed and Crucible | Written and hashed before any arm runs; the protocol is fixed by this file's hash | Not independent people. Stated |
| The fixed interface helps contract-based arms more | All arms receive the same interface text in the same position of the prompt | The interface is closer in form to Crucible's contract |
| W-llm shares blind spots with Sonnet arms | The `wrong` label comes from human acceptance examples; W-proc is non-LLM; results are reported separately for W-proc and W-llm | — |
| Holdout operators are a narrow family | Reported separately; no claim beyond the family | — |
| B2 is our implementation of an SWE-ABS-*style* strengthener, not SWE-ABS | Stated in every figure caption; doc 18 lists the differences | A reviewer may argue B2 is weaker than SWE-ABS |
| Small N | CIs only | — |

## 7. Pre-registration records (to be created before the first arm run)

`experiment/PREREG.jsonl` is append-only and holds, in order:
1. `{"event":"protocol","doc17_sha256":…}`
2. `{"event":"seeds","n":…,"order":[…],"sha256":…}`
3. `{"event":"acceptance","per_seed_sha256":{…}}`
4. `{"event":"seed_reference","per_seed_sha256":{…}}`
5. `{"event":"seal","manifest_sha256":…}` (judging set)
6. `{"event":"budget","max_usd":…,"per_task_tokens":…}`

Only then may arm events follow.

## 8. What is executed today

Nothing in this protocol has been executed. The components it depends on exist and are tested on the FIXTURE:
- seal → freeze → score lifecycle, including manifest-rewrite detection;
- the flow leak checks;
- the Harbor regrade replay;
- the attribution classifier.

The arms themselves (B1, B2, and the Crucible LLM roles) are not yet implemented. That is Tier 1 work (doc 15 §9) and, for B1/B2, Tier 2 work.

## 9. Amendments

None.
