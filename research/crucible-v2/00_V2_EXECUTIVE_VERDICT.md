# 00 — CRUCIBLE V2: Executive Verdict (18 Nov 2026)

## The verdict in five lines
1. **Keep the battlefield, change the engine.** "Executable evidence that tests reject wrong behaviour" is still the right bet for rubric criterion 2 (25%). V1's way of producing that evidence had four structural flaws:
   - independence that is not independent;
   - equivalence that is not equivalence;
   - a mutation score measured on its own training set;
   - an unchecked transfer mechanism.
2. **V2 = contract-first certifier.** It has an executable, independently reviewed contract, **per-requirement attributed witnesses**, a **sealed holdout** of wrong implementations with full denominators, regression evidence by provenance, and a **hardened Harbor package**. There are 4 stages instead of 10 gates, and no score.
3. **Novelty must be stated carefully.** SWE-ABS (ICML 2026) already uses LLM mutants to strengthen SWE-bench tests. Our defensible contribution is applying this *at generation time for new feature tasks*, *per requirement*, *on held-out wrong implementations*, *shipped inside the package*. We make no "first" claims.
4. **Harbor works, if used precisely.** We executed 8 spikes on 0.26.0 (`3cb6273`). Three documented behaviours did not hold:
   - directory artifacts with absolute symlinks are truncated, not skipped;
   - `metric.py` is ignored for local datasets;
   - inference-host auto-allow is conditional.

   We also showed a naive verifier **accepting a wrong implementation** (reward 1) while ours rejected it, and we graded an injected mutant through the real verifier via `regrade` in 19 s at no API cost.
5. **The plan is realistic only with discipline.** Tier 1 is due 28 Nov on the supplied repo. Tier 2 (the baseline experiment) is due 2 Dec. Submit on 5 Dec. Scope triggers are dated.

## What was executed in this pass (US$0 spent)

| # | Spike | Result |
|---|---|---|
| 1 | Artifact transfer | Collect-hook binary patch preserves edits, new files, deletes, renames, exec bit and binaries. The `/app` directory artifact silently truncates the tree |
| 2 | Packaging | Schema 1.4 separate verifier with a dedicated image validates and runs. Lint is clean apart from opt-in pinning/root rules |
| 3 | Network | Agent allowlist and verifier no-network are both enforced on Docker Desktop for Mac |
| 4 | Tools | Lint, oracle, nop, regrade OK. `check`/`analyze` not run (cost) |
| 5 | Metrics / errors | `metric.py` ignored locally. Agent timeout = *valid* 0; verifier timeout = invalid |
| 6 | Regrade | Refuses incomplete artifacts. Re-scored the tamper job 1 → 0 |
| 7 | Resources | About 35 s per trial with cached images; VM 7.75 GiB |
| 8 | Replay grading | Edited `agent.patch` in a copied job; regrade graded the mutant 1 → 0 in 19 s |

## Document map

| File | Content |
|---|---|
| `01_RED_TEAM_AUDIT.md` | 12 questions answered (original design, failure, evidence, correction, complexity, essential?) + 6 extra V1 errors |
| `02_COMPLETE_HARBOR_CAPABILITY_MATRIX.md` | 60 capabilities classified A–D with evidence labels; the 7 investigations; target `task.toml` |
| `03_HARBOR_EXECUTION_SPIKES.md` | The 8 executed spikes with evidence paths |
| `04_PRIOR_WORK_AND_NOVELTY_AUDIT.md` | 12 prior works; feature matrix; allowed and forbidden claims |
| `05_CERTIFICATION_ENGINE_V2.md` | Contract schema, flow policy, witnesses, holdout, regression provenance, profile, certificate schema |
| `06_ARCHITECTURE_OPTIONS.md` | 4 options scored; B chosen |
| `07_FINAL_SYSTEM_ARCHITECTURE.md` | Modules, data flow, package layout, hardened verifier, replay grading, model plan |
| `08_VALIDATION_AND_EXPERIMENT_PROTOCOL.md` | Negative controls; Baseline-vs-Crucible pre-registered protocol; statistics; agent benchmark |
| `09_COMPETITIVE_RUBRIC_MAPPING.md` | Rubric → evidence; brief checklist; where we could lose points |
| `10_MVP_AND_SCOPE_CONTROL.md` | Tiers 1–3, cut list, dated triggers, 6-minute demo |
| `11_IMPLEMENTATION_ROADMAP.md` | Day-by-day to 5 Dec |
| `12_RISK_AND_UNCERTAINTY_REGISTER.md` | 10 uncertainties, 20 risks, draft LIMITATIONS |
| `13_UPDATED_SOURCE_REGISTER.md` | Pinned Harbor sources, spike evidence, papers |
| `14_CLAUDE_CODE_IMPLEMENTATION_PROMPT.md` | Tier 1 build prompt |

## Answers to the ten decision questions

1. **Is V1 good enough?** No. It needs a **fundamental change to the certification engine**, while keeping the same goal and the same Harbor target. See the red-team findings for Q2, Q4, Q5, Q6 and Q11.
2. **Strongest V2 concept.** The contract-first certifier. Every requirement has validated "wrong twins". Tests must catch each twin *for that requirement*, and the headline number is measured on twins the tests never saw.
3. **Three most important innovations.**
   - (a) **Attributed per-requirement kills**: no credit for collateral kills.
   - (b) A **sealed discovery/holdout split** with full denominators and "unresolved" instead of "equivalent".
   - (c) **Contract examples shared verbatim** between the instruction and the tests, plus an alternative-reading probe that turns ambiguity into examples.

   The hardened Harbor verifier and the replay grading are the enabling engineering, not the innovation.
4. **Harbor functionality to integrate.**
   - Separate verifier with a dedicated image.
   - `[[verifier.collect]]` → `/crucible_out` patch artifact.
   - Phase network policies (agent allowlist, verifier no-network).
   - Oracle and nop runs.
   - `result.json` validity semantics.
   - `harbor lint` as a hard check.
   - `harbor job regrade` for re-scoring and replay.
   - `[metadata]` for version tagging.
   - `HARBOR_TELEMETRY=off`.
5. **Avoid deliberately.**
   - Working-tree directory artifacts.
   - `metric.py`.
   - `check`/`analyze` as gates.
   - Per-mutant Harbor trials.
   - Dual-blind-as-independence.
   - Any "equivalent" or "first" claim.
   - A composite score.
   - Two languages in Tier 1.
   - A web UI.
   - Multi-step tasks.
6. **Smallest impressive demo.** One feature on the supplied repo, live:
   - contract with a boundary example;
   - the probe finds an ambiguity;
   - the near-miss `>` vs `≥` is caught by exactly R2's test;
   - the sealed holdout result;
   - Harbor oracle 1 / nop 0 / regraded mutant 0;
   - one chart from the experiment.

   Six minutes, with a recorded fallback (`10` §4).
7. **Strongest measurable experiment.** Pre-registered **Baseline vs Crucible false-acceptance rate**:
   - on a shared wrong-implementation set defined by *human-written acceptance examples*;
   - graded by each arm's real Harbor verifier;
   - paired by seed (N = 8–12, ×3 repeats);
   - Wilson and bootstrap CIs;
   - with over-specification (correct-rejection) and cost reported alongside (`08` §3).
8. **Biggest uncertainties.**
   - The supplied repo (language, test speed) — resolved on 19 Nov.
   - The API budget.
   - The claude-code inference path under allowlist [UV].
   - The yield of certified tasks per seed.
   - Whether LLM contracts are good enough without heavy human repair.
9. **Implementation sequence.**
   1. Package writer and hardened verifier on the supplied repo, with a hand-written task.
   2. Contract schema, validator and renderer.
   3. LLM layer with ledger and replay.
   4. Generation roles under the flow policy.
   5. Warm sandbox and mutators.
   6. S2 attribution.
   7. S3 holdout.
   8. Reports.
   9. Negative controls → Tier 1 freeze (28 Nov).
   10. Baseline and experiment.
   11. Agent benchmark and second repo.
   12. Docs and demo.

   Day-by-day plan: `11`.
10. **Immediate next action.** Before the 19 Nov explainer, set `CRUCIBLE_BUDGET_USD` and create the new implementation repo skeleton (D1 of `11`). At the explainer, obtain the supplied repo and run the ingest spike within 2 hours. Its language and test runtime decide the Tier 1 adapter and confirm or trigger the scope plan.
