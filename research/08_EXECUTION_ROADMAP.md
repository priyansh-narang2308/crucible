# 08 — Execution Roadmap (17 Nov → 6 Dec 2026)

**Principles:**
- Ship a working vertical slice first. Never trade validity for features.
- **Feature freeze: Thu 3 Dec.**
- **Submit by Sat 5 Dec 18:00 IST**, a full day early. The deadline time and time zone are unknown (U-10).

## Priorities

| Priority | Scope | Must exist by |
|---|---|---|
| **P0** | RepoIntel; Planner; Contract; dual-blind construction; reconciler; gates **G0–G5**; packager; Harbor oracle and nop; certificate; minimal report; ≥ 10 certified tasks on the supplied repo; README and reproducible toy run | Tue 1 Dec at the latest (target 28 Nov) |
| **P1** | G6 regression adequacy and characterisation tests; G7 traceability and `harbor check`; G8 independent solvability; variation analytics (footprints); benchmark with 2 configs; naive-vs-certified experiment; calibration report; second repo | 3 Dec |
| **P2** | Rule-variant families with distinctness matrices; executable-contract mode (property-based); multi-step evolution tasks; native mutation tools; HTML report polish | Only if P1 is done by 1 Dec |

## Team roles (3–4 people)

| Role | Owns |
|---|---|
| **A: Pipeline lead / architect** | Orchestrator, schemas, Harbor adapter, packaging, CI |
| **B: Generation lead** | Planner, contract, prompts, implementer and test-author flows, reconciler, LLM gateway and ledger |
| **C: Verification lead** | Sandbox runner, mutator, near-miss, sabotage, kill matrix, gates, calibration |
| **D (if 4): Evidence and demo lead** | Variation analytics, benchmark runs, reports, demo script, deck (`Template.pptx`), video, docs |

With 3 people, D's work is split between A and C from 30 Nov.

## Day-by-day plan

| Date | Milestone / deliverables | Depends on | Owner |
|---|---|---|---|
| **Tue 17 Nov** | ✅ Research dossier; track decision (provisional) | — | All |
| **Wed 18 Nov** | Start Docker Desktop; `uv` project skeleton; `git init`; install Harbor 0.26.0; run `hello-world` with oracle and nop; **spike: separate-verifier diff-artifact flow**; choose a stand-in repo (Python, pytest < 60 s, rich domain logic); schemas v0; LLM gateway with cache and ledger | — | A, B, C |
| **Thu 19 Nov** | **Explainer.** Record every new fact into `01` (U-1…U-10). Download the supplied repo and interface spec. Run `crucible ingest` on both repos (manual if needed). **Track lock decision gate** (switch triggers S1–S3 in 02) | Explainer | All |
| **Fri 20 Nov** | **Track locked.** RepoIntel finished: baseline ×3, flaky set, coverage map, symbol index on the supplied repo. Hand-guided task #1 (a human writes the contract) through implementer → tests → package → **oracle = 1, nop = 0 in Harbor** | Ingest | A, C |
| **Sat 21 Nov** | **M1: walking skeleton.** One command takes seed → contract → P_ref → tests → Harbor package → G0–G4 automatically, on the stand-in and the supplied repo. Planner v1 (archetype catalogue) | M0 | All |
| **Sun 22 Nov** | Mutator v1 (diff-targeted textual operators, Python and JS) plus kill matrix; stub implementations | M1 | C |
| **Mon 23 Nov** | Near-miss generator plus probe-based equivalence filter; RKR metric; surviving-mutant repair loop | 22 Nov | C, B |
| **Tue 24 Nov** | **M2: G0–G5 complete.** Calibration negative controls #1–4. Reconciler hardening. First batch of 10 candidates on the supplied repo | M1 | All |
| **Wed 25 Nov** | G6 sabotage plus characterisation-test generation; G7 traceability; `harbor check` integration | M2 | C, A |
| **Thu 26 Nov** | Variation analytics (footprint signatures, distance matrix, dedupe); Planner diversity tuning | M2 | D / B |
| **Fri 27 Nov** | **Batch run #1:** 30–40 candidates on the supplied repo → funnel stats; fix the top 3 failure causes | M2 | All |
| **Sat 28 Nov** | **M3: P0 complete** (≥ 10 certified tasks). G8 independent solvability on certified tasks; generalisation run on the second repo | 27 Nov | A, B |
| **Sun 29 Nov** | Benchmark: 2 configs × certified set (budget-capped); `harbor analyze` triage | M3 | D |
| **Mon 30 Nov** | Naive-vs-certified experiment; calibration report complete; equivalent-mutant hand audit (10% sample) | M3 | C, B |
| **Tue 1 Dec** | Evidence report generator (MD and HTML); `COSTS.md`; `LIMITATIONS.md`; P2 decision (go or no-go) | All | D, A |
| **Wed 2 Dec** | Crucible's own test suite green; `make verify` (toy replay run) from a **fresh clone on a second machine**; README and setup docs | 1 Dec | A |
| **Thu 3 Dec** | **Feature freeze.** Demo script rehearsal ×2; record a backup demo video; deck rebuilt from 04, 06 and 10 | Freeze | D, All |
| **Fri 4 Dec** | **Final batch run** with frozen code and thresholds → final dataset and evidence; fix only blocker bugs | Freeze | All |
| **Sat 5 Dec** | Clean-room reproduction check; secrets scan (`gitleaks`); licence and reuse disclosure; **submit by 18:00 IST** | 4 Dec | A |
| **Sun 6 Dec** | Buffer only. Verify the submission renders and opens. No new work | — | — |
| 7–20 Dec | If shortlisted: rehearse a 5–7 min live demo; prepare the Q&A deck; optional P2 work on a branch (never in the submitted tag) | Finalist news | All |

## Critical path
Interface spec plus repo (19 Nov) → ingest (20 Nov) → walking skeleton (21 Nov) → G5 (24 Nov) → batch run (27 Nov) → benchmark and experiment (29–30 Nov) → freeze (3 Dec).

**A 2-day slip on the walking skeleton cuts P1 scope.** Never cut G3, G4 or G5.

## Daily cadence
- 15-minute stand-up: yesterday, today, blockers, spend so far.
- An end-of-day "evidence commit": every day leaves behind at least one artifact that judges could inspect.
- The budget ledger is reviewed daily against the cap.
