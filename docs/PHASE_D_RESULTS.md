# Phase D results

**Spend $0. Model calls: 0. Fixture: `fixtures/lendlib` (SYNTHETIC).**
Evidence: `evidence/phase-d/lendlib/` (redacted; holdout items removed, MANIFEST hashes kept).

## Task 1: F3 "overdue block": done end to end

### Discovery

* Baseline: 11 stable_pass, 0 flaky, 0 failing, over 3 runs.
* Ranking: **F3 35**, F2 33, F4 33.
* Rejected:
  * F1: RETURNED is a natural terminal state.
  * Reservation queue: too broad.
  * Two D5 candidates: ambiguous.
* Approval: the human approved F3 ("F3 overdue block (Recommended)"). The approval is bound
  to discovery `8bb13edd…`.

### Contract

* 4 requirements: R1 borrow block, R2 renew block, R3 which loans count, R4 precedence.
* 21 scenarios: 19 in v1, plus 2 added by repair.
* Extended validation: 0 errors, 1 warning (R4 comparison qualifier).

### Base and reference (in-process and Harbor)

* Reference: 21/21.
* Base: fails 12/21.

### Twins and repair

| Twin | Target | Pre-repair | Post-repair (Harbor-backed) |
|---|---|---|---|
| tw_R1_no_borrow_check | R1 | killed | **collateral** (S1b/d/e plus R3/R4 scenarios) |
| tw_R1_after_side_effect | R1 | killed | **misattributed**: only R4 ordering scenarios fail. The spec mislabels an ordering defect as R1, and the classifier caught it |
| tw_R2_no_renew_check | R2 | killed | collateral |
| tw_R3_inclusive_due | R3 | killed | **misattributed**: the off-by-one shows up in R1/R2 boundary scenarios |
| tw_R3_any_status | R3 | killed | attributed |
| tw_R4_after_lookup | R4 | **survived** | attributed (S4f) |
| tw_R4_after_borrower | R4 | **survived** | attributed (S4f, S4g) |

**Repair.** The 2 surviving R4 twins exposed a real gap: there was no scenario for "renew
while overdue with an unknown or foreign loan". One bounded repair iteration added S4f and
S4g. Nothing was removed.

### Harbor (0.26.0, real Docker)

* Gates that passed: package, lint, env build, oracle, nop, separate verifier, artifact
  collection, reward validity.
* Reproducibility: NOT_RUN (`--no-repeat`, to save time).
* Total runtime: about 6 minutes.

### Certificate: **NOT_CERTIFIED**

| Requirement | Status | Why |
|---|---|---|
| R1 | NOT_CERTIFIED | No attributed twin |
| R3 | NOT_CERTIFIED | Only one attributed twin; `min_twins` is 2 |
| R2 | WEAK | |
| R4 | WEAK | |

Blocking gates:

* review independence NOT_RUN (authorship not recorded; it is a single author anyway);
* holdout adequacy NOT_RUN (denominator 1 < 5);
* reproducibility NOT_RUN;
* policy review WEAK (placeholder team);
* regression trust WEAK (R-A).

This is the correct outcome, not a failure of the pipeline. The thresholds were not lowered.

## Tests

* New: `tests/phase_d`, 19 tests (15 for F3, plus 4 added with F2). They cover intel determinism, the state machine, discovery
  scoring and rejection, approval binding, contract validity, contradiction detection,
  refusal without approval or with the wrong candidate, twin generation and anchor
  uniqueness, repair being add-only, and the private-guard fix.
* Non-Docker suites: **279 passed**.

## Task 2: F2 "LOST recovery": done end to end

### Approval and contract

* Approval: the human approved F2 in chat ("Yes, do F2"). Approval entry `98cafcaf…`,
  chained after F3's entry.
* New operation: `recover_lost(actor_id, loan_id, today)`.
* 4 requirements:
  * R1: LOST → RETURNED, with returned_on = today.
  * R2: the copy becomes available, plus one `recover_lost` audit event.
  * R3: librarian or admin only, and the actor must be active.
  * R4: precedence. Actor checks, then loan lookup, then state check.
* 24 scenarios (12 public). Validation, grounding and extended validation: 0 errors.
* One contract error was caught by the reference run and fixed before any twin existed: S2b
  expected 3 events for the copy, but the setup's `add_copy` event makes it 4.

### Design lesson from F3

Each requirement got its own observable: R1 status/returned_on, R2 availability/events, R3
denial, R4 error kind. The aim was to let twins be attributed to one requirement.

### Base and reference

* Reference: 24/24.
* Base: fails 23/24. S2e ("a LOST copy can't be borrowed") is pre-existing behaviour.

### Twins (8; 4 discovery, 4 holdout; Harbor-backed verifier)

* **Attributed: 7 of 8.**
* **Collateral: `tw_R3_members_allowed`.** The R4 precedence scenarios S4e and S4f also use a
  member-role actor. I did not tune the tests to the twins after seeing this result.
* **No twin survived**, so the repair loop had nothing to fix.

### Harbor (0.26.0, real Docker)

* Same 8 gates PASS as for F3; reproducibility NOT_RUN.
* Runtime: about 7 minutes.

### Certificate: **NOT_RUN**

* All 4 requirements are WEAK. None is NOT_CERTIFIED, an improvement on F3's two.
* The overall status is NOT_RUN because of three gates:
  * review independence;
  * holdout adequacy (1 < 5);
  * reproducibility.
* Also blocking: policy review WEAK and regression trust WEAK (R-A).

### Fix found while doing F2

`discover.approved()` returned only the latest approval, so approving F2 silently
de-approved F3. The factory now uses `discover.approvals()`, the set of every candidate
approved for that discovery record. This is covered by a test.

## Task 3 (F4 deactivation vs loans): NOT RUN

## What would make F3 CERTIFIED

1. Make the R1 and R3 twins attributable. That means splitting the shared overdue check out
   of the precedence scenarios, or relabelling twins only through a recorded review.
2. A holdout of at least 5 valid items.
3. Real independent reviewers and a policy approver in `team.toml`.
4. A repeat Harbor run.
5. Closing R-A (an independent regression oracle).
