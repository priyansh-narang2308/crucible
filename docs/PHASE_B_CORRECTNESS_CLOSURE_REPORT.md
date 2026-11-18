# Phase B: correctness closure report

**Date:** 2026-11-18. **Scope:** Phase B of the Phase 3 plan (`docs/PHASE3_CURRENT_STATE_AND_PLAN.md`), items B1–B7.

**Labels used in this report:**
- **FIXTURE:** results come from the hand-written minishop fixture repository, not from the organiser repository.
- **SYNTHETIC:** results come from test doubles or hand-written answers, not from a model.

**Not done in this phase:**
- No live model call.
- No external repository downloaded.
- No UI, presentation or Phase C work.
- No Docker resources other than this project's labelled fixture images were touched.

## Summary

| Exit criterion | Result | Evidence |
|---|---|---|
| 1. Private scenarios cannot reach the reference generator | **Met** | Projections and a content guard (B1); 18 flow tests |
| 2. Holdout criteria affect certification | **Met** | `holdout_adequacy` / `holdout_integrity` gates plus per-requirement rule (B2) |
| 3. NOT_RUN handled correctly | **Met** | A missing or unexecuted mandatory gate gives NOT_RUN, never PASS (B2) |
| 4. Reviewer independence is identity-derived | **Met** | `team.toml` plus `team.assess_independence`; caller flag removed (B3) |
| 5. Conflicting verdicts cannot silently disappear | **Met** | Conflicts kept and only settled by an adjudicator `resolution` (B3) |
| 6. Automated repair loop actually executes | **Met, offline only** | Runs end to end through the real Docker verifier with **replayed SYNTHETIC answers**. No model has ever been called (no budget) |
| 7. Holdout sealed through repair | **Met** | Sealed before the loop. Ledger order is seal < repair < freeze < score. Repair after the freeze is refused |
| 8. R-A fixed or CERTIFIED strictly blocked | **R-A narrowed, NOT fixed. CERTIFIED blocked** | Two targeted attacks still succeed (`_RESIDUAL` tests). The `regression_trust` gate caps every task at WEAK or below |
| 9. Docker security tests execute | **Met** | Suites 6, 7 and 8 ran in Docker; none skipped |
| 10. Every blocker recorded with evidence | **Met** | Certificates list every gate and blocker; see `evidence/phase-b/` |

**No task can currently reach CERTIFIED, by design.** Three things prevent it, each independently:
- the policy file has not been approved by the team;
- `team.toml` contains only placeholder reviewers;
- residual R-A is open.

---

## B1: Role information leakage

**Defect.** `roles.implement_reference` and `roles.generate_twins` sent `yaml.safe_dump(contract)` to the model. That was the full contract, including private scenarios and their expected values.

**Fix (two layers):**
1. **Projections** (`src/crucible/projections.py`). Each role receives a purpose-built view:

   | Role | Receives | Never receives |
   |---|---|---|
   | reference_implementer | summary, interfaces, requirement rules, public examples, non-goals, public instruction, source | private scenarios, expected values, holdout |
   | twin_generator_* | requirement rules, public examples, reference patch | private scenarios, holdout |
   | test_author | summary, rules, non-goals, public scenarios, interfaces | reference implementation |
   | test_repairer | rules, non-goals, current scenarios (it extends the hidden suite), discovery survivors | holdout content |

   `flow.ALLOWED` no longer accepts the raw `contract` kind for any generation role.

2. **Content guard.** `projections.private_guard` fingerprints three things:
   - private scenario ids, matched as whole words;
   - rendered step lines that occur only in private scenarios;
   - private expected values, in canonical JSON and YAML forms.

   `flow.assemble` *requires* this guard for every role that must not see private scenarios, and scans the finished prompt (template + all artifacts). This catches leaks from mislabelled artifacts, the source pack, the instruction and the template.

**Tests:** `tests/flow/test_role_information_flow.py`. All four generation roles are exercised through `pipeline.generate` with a recording provider and their prompts inspected. Indirect-leak tests cover private material injected via a repository file, the instruction, the template, a twin patch and a mislabelled artifact.

## B2: Holdout as a mandatory gate, and NOT_RUN

**Defect.** `attribution.task_status` ignored holdout results; there were no thresholds and no NOT_RUN status.

**Fix:**
- **`certification.toml`** (committed; sha256 recorded in every certificate) defines:
  - the minimum valid denominator (5);
  - the maximum invalid share (0.5, beyond which the gate is NOT_RUN);
  - the maximum unresolved share (0.2, beyond which it is WEAK);
  - minimum detection (0.8) and attributed (0.5) shares, measured against adjudicated items;
  - zero detection gives FAIL;
  - timeouts count as invalid, not as kills;
  - invalid items are excluded from the detection denominator;
  - at least 1 attributed holdout kill per requirement;
  - mandatory gates;
  - missing evidence gives NOT_RUN;
  - required regression trust level;
  - repair iteration limit (3).

  `policy.load` rejects unsafe values; for example, `missing_evidence = "PASS"` is refused.

  The thresholds are an **initial policy written before tuning**, not calibrated on real repositories. The file's `[review] status = "proposed"` makes the `policy_review` gate WEAK until a team member approves it.
- **`src/crucible/policy.py`**: gates are PASS / WEAK / FAIL / NOT_RUN, each with reasons and evidence. `decide()` applies this precedence:
  1. any mandatory gate FAIL, or any requirement NOT_CERTIFIED → **NOT_CERTIFIED**;
  2. otherwise any NOT_RUN or missing gate → **NOT_RUN**;
  3. otherwise any WEAK → **WEAK**;
  4. otherwise **CERTIFIED**.

  It returns every blocker and computes no score. Requirement-level `REJECTED` was renamed `NOT_CERTIFIED`.
- **Holdout influences decisions at two levels.** At task level, through the `holdout_adequacy` and `holdout_integrity` gates. At requirement level, a requirement with fewer than `min_attributed_per_requirement` attributed holdout kills is WEAK.
- **Integrity:**
  - a modified test file or verifier identity after the freeze is caught, and the gate FAILs;
  - a repair iteration recorded after the freeze is refused;
  - repair recorded before the seal is refused;
  - previously these raised exceptions; they now become explained NOT_CERTIFIED results.

**Executed behaviour** (`evidence/phase-b/holdout/holdout_gate_matrix.json`):

| Case | Gate |
|---|---|
| 100% detection | PASS |
| Partial detection (4/6 detected, 2/6 attributed) | WEAK |
| Zero detection (all adjudicated true misses) | FAIL → task NOT_CERTIFIED |
| All invalid | NOT_RUN |
| All unresolved | WEAK (must be adjudicated) |
| Empty holdout | NOT_RUN |
| All timeouts | NOT_RUN (timeouts are not kills) |
| Valid denominator below 5 | NOT_RUN |
| Not executed | NOT_RUN |
| Tests modified after freeze | holdout_integrity FAIL → NOT_CERTIFIED |
| Verifier identity changed after freeze | holdout_integrity FAIL → NOT_CERTIFIED |

On the FIXTURE, through the real verifier, the holdout has 5 valid items. 5/5 are detected but only 2/5 attributed, below 0.5, so `holdout_adequacy` is **WEAK**. R3 has no attributed holdout kill and is WEAK for that reason too.

## B3: Reviewer identity and conflicts

**Defect.** `ReviewLog.record(independent=...)` stored whatever the caller passed, and `certify` trusted it. Authorship was not recorded. Conflicting verdicts were folded "last one wins".

**Fix:**
- **`team.toml`** contains:
  - stable ids, kind (human/model/scripted), team and roles;
  - contract authorship bound to the contract hash;
  - optional review assignments.

  Real team data has not been supplied, so the members are `UNASSIGNED-*` placeholders. A placeholder can never review independently or adjudicate. Generated contracts get an `authorship.json` from `crucible generate`. A contract changed by the repair loop inherits its parent's authors plus the repairer's identity.
- **`team.assess_independence`** treats a reviewer as independent only if they are:
  - registered in `team.toml`;
  - not a placeholder;
  - human;
  - holding the reviewer role;
  - not an author;
  - assigned to the task, if assignments exist.

  Unknown authorship gives NOT_RUN. Only reviewers who gave a verdict on every scenario are considered.
- **`review.py`:**
  - `independent=` is rejected outright;
  - every entry records identity, UTC time, contract hash and decision, in a hash-chained append-only log;
  - for each item, each reviewer's latest verdict counts;
  - differing reviewers produce a preserved conflict, which counts as a review error for scenarios, as "not a witness" for twins and as "unadjudicated" for survivors;
  - a conflict is settled only by a later `resolution` entry from an adjudicator who is not a contract author;
  - a new disagreeing vote after a resolution reopens the conflict;
  - static `review.yaml` `independent:` fields are ignored.
- `requirement_status(review_independent=...)` now **defaults to False**: without a demonstrated independent review, no requirement can be CERTIFIED.

**Demonstration:** `evidence/phase-b/reviewers/conflict_demo.json`. Two reviewers disagree. The contract author's attempt to adjudicate is refused. An independent adjudicator resolves it, with both verdicts kept. The shipped placeholder is not independent.

## B4: The repair loop

**Defect.** `certify` wrote `repair_packet.md` and stopped.

**Fix:** `src/crucible/repair.py` runs this cycle:
1. discovery execution;
2. survivor packet, assembled through `flow` with the sealed set;
3. `test_repairer`;
4. strict proposal validation: private only, new id, exactly one requirement, contract still valid;
5. hidden-suite rebuild (`package.rebuild_hidden_suite`, which refuses any change to the agent-visible instruction);
6. reference revalidation: proposed scenarios that fail on the reference are dropped and the suite rebuilt;
7. discovery re-execution;
8. repeat, bounded by `[repair] max_iterations`.

`certify` seals the holdout first, runs the loop, then freezes and scores. Each iteration records:
- prompt and output sha256, with the texts in the run directory;
- survivors before and after;
- proposed, accepted and rejected scenarios, with reasons;
- reference revalidation;
- the decision.

These records also go into the holdout ledger. The CLI path is `crucible certify --repair-replay CASSETTE` (offline) or `--repair-budget budget.toml` (live; **never run**).

**What actually ran.** There is no budget, so no model was called. `fixtures/minishop/repair/scripted_answers.yaml` holds two **hand-written, SYNTHETIC** repairer answers. `scripts/record_repair_cassette.py` bound them to their exact prompts in `cassette.json` using `ScriptedProvider`, which is marked `source: scripted`. Tests replay that cassette with `ReplayProvider`; a changed prompt fails with `ReplayMiss`. Through the **real Docker fixture verifier**:
- **Iteration 1:** survivors `d-cart-const_perturb-000` and `-008`. Accepted: two new private scenarios, `S1f_cent_rounding` and `S1g_save10_empty_cart`. Reference revalidated with reward 1. Mutant `-008` killed.
- **Iteration 2:** survivor `-000` remains. It is an **equivalent mutant**: `quantize(Decimal("0.02"))` uses only the exponent, exactly as `0.01` does. The scripted answer proposes nothing, so the loop stops with "no valid scenario proposed". The mutant is left for human adjudication; it is not forced.
- The holdout was then frozen and scored, and integrity passed.
- The repaired contract no longer matches the stored review hash. Its authors are recorded as the fixture author plus `scripted:repair-fixture`. The task is therefore **NOT_CERTIFIED** until the new scenarios are reviewed. This is intended.

**Not demonstrated:** a live model acting as repairer, and repair quality on a real repository.

## B5: Residual R-A (regression forgery)

**Finding.** Every regression outcome is produced inside a process that runs candidate code. Whatever channel the judge reads, the candidate can in principle forge it: JUnit, exit status or output. A sound fix needs an observation point outside every candidate process. That oracle does not exist yet.

**Implemented (raises the bar; not a fix).** Each regression test now *also* runs in its own isolated untrusted process:
- judge-chosen random order;
- fresh output directory and random record name per process;
- the exit status is authoritative;
- the JUnit record must exist, hold exactly that one test and agree with the exit status;
- the result must agree with the existing combined run, which carries random must-fail and must-pass tripwires;
- a combined run that exits 0 is a forgery signal, because the must-fail tripwire is always present;
- a test passes only if both channels pass.

The verifier reports `trust_level = "isolated_targetable"`, and `certification.toml` requires `independent_oracle`. **The `regression_trust` gate is therefore WEAK on every task, so CERTIFIED is impossible while R-A is open.**

**Adversarial results** (real fixture verifier container; `tests/security/test_regression_observation.py`, plus updated A10b/A10c):

| Attack | Result |
|---|---|
| Targeted JUnit rewrite of one test (former residual A10b), base64-obfuscated variant (A10c) | **Detected** (exit 1 disagrees with forged record) |
| Fabricated passing record | Detected |
| Missing record | Fails closed |
| Truncated XML / malformed XML | Detected |
| Record replaced by a symlink | Not followed; fails |
| Import-time `os._exit(0)`, blanket and targeted at the isolated process | Detected (exit 0 without a record) |
| Candidate `pytest.ini` / `setup.cfg` / `tox.ini` / `pyproject.toml` config | Ignored (trusted `-c`); test fails |
| Blanket pytest report patching | Detected by tripwire |
| Planting files in `/run`, `/tmp`, `/logs/verifier`; deleting other outputs | No effect |
| **Rewrite record AND force exit 0 only in the isolated process (R12)** | **STILL SUCCEEDS: open residual** |
| **Patch pytest's report for the one target test (R13)** | **STILL SUCCEEDS: open residual** |

R12 and R13 are named `_RESIDUAL`. They pass *because the attack works* and are counted separately, never as security passes. The feature layer, which carries all requirement credit, is unaffected: candidates never see expected values there.

## B6: Test evidence

Each suite was run separately with `scripts/run_phase_b_suites.py`. Raw logs and JUnit are in `evidence/phase-b/suites/<suite>/`; the summary is in `evidence/phase-b/summary.{json,md}`.

| Suite | Collected | Passed | Failed | Errors | Skipped | Residual demos | Exit | Seconds |
|---|---|---|---|---|---|---|---|---|
| Pure unit suite | 96 | 96 | 0 | 0 | 0 | 0 | 0 | 2.5 |
| Role-information-flow suite | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 0.6 |
| Holdout-integrity suite | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 17.9 |
| Reviewer-independence suite | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 0.5 |
| Repair-loop offline replay suite | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 11.2 |
| Security attack suite (Docker) | 38 | 38 | 0 | 0 | 0 | 2 | 0 | 74.4 |
| Docker verifier suite | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 54.7 |
| Fixture end-to-end CLI suite (Docker) | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 65.3 |

Total: 227 tests, 227 passed, 0 failed, 0 errors, 0 skipped; 2 of the security passes are `_RESIDUAL` demonstrations (attack succeeds), not security passes.

Harbor regression check (existing Harbor suite, run separately): 9 passed (`evidence/phase-b/suites/9-harbor-regression-check/pytest.log`).

**Failure classification:** no failures, errors or skips in the final run. During development, two existing tests failed, as intended, when B5 landed: A10b and A10c asserted that the old forgery *succeeds*. They now assert detection, with their history kept in the docstrings.

**Environment:** macOS 27.2.1 arm64, Python 3.12, pytest 8.3.3, Docker 29.9.3, Harbor 0.26.0, 0 Anthropic API calls. Full record including verifier image ids in `evidence/phase-b/summary.json`. Suites ran on a dirty tree at 2a937ce; that tree is committed as the B6/B7 commit below.

## B7: Evidence and Git

`evidence/phase-b/` (committed; sealed holdout item descriptions and lines are redacted):
- `summary.md` / `summary.json` and `suites/*/{pytest.log,junit.xml}`;
- `security/security_results.md`;
- `holdout/holdout_gate_matrix.json`;
- `repair/docker_iterations.json` and `repair/replay_cost_ledger.jsonl` (2 calls, $0, `live: false`);
- `reviewers/conflict_demo.json`;
- `certificates/`: fixture certify, CLI e2e, CLI e2e with repair replay, Docker repair run;
- `REPRODUCE.md`.

Commits:
- `566df88` B1: role-specific contract projections and private-scenario guard
- `1b7127d` B2/B3: certification policy gates, NOT_RUN, computed reviewer independence
- `98e1619` B4: bounded repair loop executes end to end (offline replay)
- `2a937ce` B5: isolated regression observation; R-A narrowed, CERTIFIED capped
- B6/B7: suites, curated evidence, repaired-contract authorship lineage
- docs: Phase B correctness closure report

History was preserved: no rebase, no reset, no AI co-author trailer. AI assistance is disclosed here and in the fixture metadata. The fixture contract, variants, review and scripted repair answers were written in a Claude Code session; `team.toml` identities `agent:claude-opus-5-5-session` and `scripted:repair-fixture` record this.

## Source files changed

| File | Change |
|---|---|
| `src/crucible/projections.py` | **new**: role projections, private guard |
| `src/crucible/flow.py` | projection kinds; guard required for private-blind roles |
| `src/crucible/roles.py` | roles use projections |
| `src/crucible/policy.py`, `certification.toml` | **new**: policy, gates, decision |
| `src/crucible/team.py`, `team.toml` | **new**: registry, authorship, independence |
| `src/crucible/review.py` | identity-only entries, conflicts, resolutions |
| `src/crucible/attribution.py` | NOT_CERTIFIED naming, holdout per requirement, independence default False; `task_status` removed |
| `src/crucible/certify.py` | gate-based certificate v2, repair hosting, integrity failures as results |
| `src/crucible/holdout.py` | repair-vs-freeze ordering checks |
| `src/crucible/repair.py` | **new**: bounded repair loop |
| `src/crucible/package.py` | `rebuild_hidden_suite` |
| `src/crucible/llm.py` | `ScriptedProvider` |
| `src/crucible/verifier/judge.py` | isolated regression observation, combined-run checks |
| `src/crucible/residuals.py` | R-A updated (narrowed, still open) |
| `src/crucible/cli.py`, `pipeline.py` | policy/team/repair options; `authorship.json` |
| `fixtures/minishop/review.yaml` | reviewer id points to the registry identity |
| `fixtures/minishop/repair/` | **new**: SYNTHETIC scripted answers + cassette |
| `scripts/` | cassette recorder, suite runner, evidence builder |
| `tests/flow`, `tests/holdout_gate`, `tests/reviewers`, `tests/repair`, `tests/security/test_regression_observation.py`, `tests/fakes.py` | **new** suites |

## Remaining residuals

| Id | State after Phase B |
|---|---|
| R-A | **Open, narrowed.** Targeted all-channel forgery (R12) and targeted report patching (R13) succeed. CERTIFIED is blocked by policy |
| R-B | Open: DNS/ICMP from the Harbor verifier sidecar (not in Phase B scope) |
| R-D | Untested: kernel/Docker escape, memory beyond the container cap |
| R-E | Open: `.gitattributes` export line endings |
| R-F | Defence in depth: setuid via patch |
| R-G | Open: everything here ran on the FIXTURE only |

**Also open:**
- **Thresholds are uncalibrated.** They hold an initial policy, not empirically tuned values.
- **Repair quality is unmeasured.** The repair loop has only run with scripted answers.
- **Real reviewers are needed.** `team.toml` still holds placeholders.
- **Discovery survivors need adjudication.** `d-cart-const_perturb-000` (equivalent) awaits human adjudication.
- **Isolated regression adds runtime.** It costs one extra process per regression test; this is unmeasured on large suites.

## GO / NO-GO for Phase C

**GO, with conditions.** Phase B's purpose was a certification engine that does not hand out misleading statuses. It now:
- refuses CERTIFIED whenever a mandatory gate is unexecuted, weak or failed;
- names every blocker;
- keeps holdout sealed through repair;
- keeps private scenarios away from the reference and twin generators;
- computes independence instead of trusting a flag.

Phase C (Harbor first-class) does not depend on closing R-A, because the policy cap already prevents R-A from producing a misleading CERTIFIED.

Conditions:
1. Phase C needs your OK to download one small permissively licensed repository.
2. The certification policy and real reviewer identities need team input before any CERTIFIED claim. They do not block Phase C engineering.
3. Do not describe R-A as fixed anywhere in the submission.
