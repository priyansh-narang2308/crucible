# 10 — Demo Strategy

**Assumption [UA]:** a 5–7 minute live slot with Q&A. The real format is unknown (U-6). Below is a 6-minute cut and a 3-minute cut.

**Rules:**
- **Never depend on a live LLM or Docker build to show the core claim.** Live steps use pre-built images and the replay cache. The "fully live" run starts in the background at the beginning and is revealed at the end.
- **One story, one task.** The audience follows *a single feature* from seed to certificate.

## The 6-minute demo sequence

| t | Beat | What judges see | Claim it proves |
|---|---|---|---|
| 0:00 | **Hook** | One slide: "SWE-bench Verified: 93 expert reviewers, and still 5.2% of tasks had tests too weak to catch wrong patches [UTBoost]. Generated tasks are worse. *How do you trust a test you didn't write?*" | Problem is real (impact) |
| 0:30 | **Start the live run** | `crucible forge --seed S07 && crucible certify S07` starts in a side terminal (background; it finishes by about 4:30) | It's real and automatic (implementation) |
| 0:45 | **Repo → plan** | `crucible plan` output: 10 archetypes × integration points on the supplied repo; duplicates rejected | Variation is designed in, not cosmetic |
| 1:30 | **Contract** | The S07 contract: 5 requirements, explicit boundaries, regression obligations | Clear, achievable requirements |
| 2:00 | **Dual-blind** | Split screen: the implementer never saw the tests, and the test author never saw the code (audit log lines) | No circularity |
| 2:30 | **The kill shot** ⭐ | Apply the R1 near-miss ("ties broken by highest id instead of lowest"). Run the tests → **`test_r1_tie_break` FAILS**, highlighted in the kill matrix, linked to R1 | **Tests catch incorrect behaviour**, per requirement |
| 3:15 | **Regression shot** | Apply a sabotage to the *existing* discount-code logic on top of the correct reference → existing tests FAIL | Regression checks protect existing functionality |
| 3:45 | **Harbor proof** | `harbor view`: oracle reward 1 ×3, nop reward 0; independent agent (different model) solved it from the instruction alone | Solvable, Harbor-native |
| 4:15 | **Variation** | Footprint heatmap across ~20 tasks; distinctness matrix for promotion-rule variants ("a reworded duplicate would be green here; ours are red") | Meaningful variation is *proven* |
| 4:45 | **What certification buys** | One chart: false-acceptance rate, naive vs certified (actual measured numbers, whatever they turn out to be) plus the agent pass-rate table across 2 configs | Impact on evaluating AI coding systems |
| 5:15 | **Honesty slide** | Funnel: 40 seeds → N certified, with reasons for rejection; top 3 limitations; total cost $X | Engineering judgement and honest limits |
| 5:40 | **Reveal live run** | The background run has finished → its new certificate.json is green (or, if it failed a gate, we show *why*. That is a feature, not a bug.) | Repeatability |
| 6:00 | Close | "Every task ships with proof." | — |

**3-minute cut:** Hook → Contract → Kill shot → Harbor proof → Variation heatmap → What certification buys → Close.

## Backup plan
- A pre-recorded screen capture of the full demo (Thu 3 Dec), stored locally and in the submission.
- All artifacts are viewable offline (static HTML report plus `harbor view` on stored jobs).
- If Docker fails on stage: show the kill matrix CSV and stored job results. The evidence is pre-computed by design.

## Likely judge questions, with evidence-based answers

| Question | Answer | Evidence to show |
|---|---|---|
| "Your tests are LLM-written. Why trust them?" | We don't trust them; we measure them. Each requirement has a near-miss implementation that must be rejected; mutation score and kill attribution are per task. | `kill_matrix.csv`, `certificate.json` |
| "Couldn't the near-misses share blind spots with the tests?" | Yes. That is a stated limitation. We reduce it by using a different model for near-misses, by validating that each near-miss is behaviourally different on probes, and by adding rule-based mutants that involve no LLM. | `LIMITATIONS.md`, probe logs |
| "What about equivalent mutants?" | We filter them with differential probes, report raw and filtered scores, and hand-audited a 10% sample. The audit result is reported. | audit table |
| "Are these tasks realistic?" | Features come from the repo's own domain and integration points; ≥ 6 archetypes; sizes 5–150 LoC; independent agents solve them from the instruction alone. | footprints, G8 results |
| "Isn't 20 tasks too few?" | The brief says "meaningful variation beats a high task count". The pipeline is batch-capable; our cost per certified task is $X, so scaling is a budget decision. | `COSTS.md`, funnel |
| "Does it generalise?" | Same code ran on a second repo of a different domain or language, with config changes only. | second-repo funnel |
| "How do you stop agents from cheating?" | Separate verifier, artifact sanitisation, single-commit history, network policy, canary, `harbor analyze` on all trials. | `leakage.json`, analyze outputs |
| "Did you manually fix anything?" | Every manual step is in `MANUAL_INTERVENTIONS.md` (target: none in the final batch). | that file |
| "Why not just use FeatureBench's method?" | It recovers removed features. The brief asks for new ones, and contamination risk is high on public repos. We include ablation only as a fallback mode. | 03 / 05 |
| "What did it cost?" | Ledgered per call: total $X, $Y per certified task. | `ledger.jsonl` |
| "What would you build next?" | Executable-contract property testing for rule-heavy domains; multi-step feature-evolution tasks; integrating the certificate into Harbor Hub metadata. | roadmap |

## Demo-day checklist
- Pre-pull all images.
- Warm the replay cache.
- Charge the laptop and bring an HDMI adapter.
- Have an offline copy of the report.
- Prepare a hotspot.
- Have a terminal font-size preset.
- Disable notifications.
- Rehearse ×3 with a timer.
- One person drives; one narrates.
