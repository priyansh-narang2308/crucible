# 00 — Executive Strategy

**Team:** The Blacklisted · **Event:** Innodata AI Hackathon 2026 (Hack2skill) · **Date:** 17 Nov 2026 · **Status:** Research complete. Track provisionally locked; final confirmation at the 19–20 Nov checkpoint.

---

## 1. Executive verdict

**Choose Track 1 (Coding Task Factory) and build CRUCIBLE: a certified feature-task factory for Harbor.**

Crucible generates new feature-development tasks on the supplied repository. It treats every generated task as a hypothesis, and it ships only the tasks that survive an executable certification gauntlet:
- **Oracle = 1** (solvable).
- **Nop = 0** and every feature test fails on the base repo (non-vacuous).
- **Every requirement has a near-miss wrong implementation that the tests reject** (adequacy).
- Diff-targeted mutation score.
- **Sabotaged existing code is caught** (regression protection, measured).
- An independent agent solves it from the instruction alone.
- No leakage.

Variation is planned across 10 behavioural archetypes and **proved by execution**: footprint distances, plus a cross-execution distinctness matrix. Every task carries a `certificate.json` and a kill matrix. Rejected tasks are published with their reasons.

**Why:**
1. The rubric gives 50% to implementation and validity. In Track 1, validity is genuinely hard (UTBoost: 5.2% of expert-reviewed SWE-bench Verified tasks have insufficient tests). The organisers ask outright for proof that "tests catch missing or incorrect behaviour".
2. Harbor's own tooling admits it cannot guarantee verifier correctness. `lint` is static; `check` and `analyze` are LLM judges.
3. The median competitor will probably generate tasks with an LLM and run them once. Executable, requirement-level evidence is rare, hard to copy in 17 days, and directly scored.
4. In Track 2, the organisers' own example (the bar chart) already gives every team the validity trick, so differentiation there depends on domain choice and on VLM quota we don't control.

**Confidence:**
- About **60%** that Track 1 is the better track for us. On the rubric the best concepts score 9.0 (T1) against 8.15 (T2), but Track 1 carries more execution risk.
- A **25–35%** chance of first place if P0 and P1 are delivered. **Winning is not guaranteed.**

## 2. What makes this hackathon hard (what competitors will underestimate)
1. **Weak tests look exactly like strong tests** until you run wrong code against them. Most teams will never run wrong code.
2. **Circularity.** When the same model writes the solution and the tests, the tests encode the solution's quirks.
3. **"Meaningful variation" has to be shown, not asserted.** Reworded tasks are easy to produce and hard to tell apart without execution.
4. **Regression protection** gets claimed constantly and almost never measured.
5. **Reproducibility.** Docker images, flaky tests, LLM nondeterminism and the history leak (agents reading future commits).
6. **Judges may read rather than run the code.** Evidence has to be pre-generated and readable.
7. **Unknown inputs.** The repo, the interface spec and the model limits arrive around 19 Nov. Anything that assumes a particular stack is fragile.

## 3. Both-track analysis (summary; full detail in 02 and 03)

| | Best T1: Crucible | Best T2: CircuitSight | T2: EgressLens |
|---|---|---|---|
| Implementation 25% | 8 | 8 | 8 |
| Validity 25% | **10** | 9 | 8 |
| Variation 20% | 9 | 9 | 8 |
| Originality 15% | **9** | 6 (prior art: Circuit-MLLM, AMSbench, ElectroVizQA) | 7 |
| Impact 15% | 9 | 8 | 9 |
| **Weighted** | **9.00** | 8.15 | 8.00 |
| P(execute to plan) [EI] | ~0.70 | ~0.85 | ~0.85 |

Expected value (score × P) slightly favours Track 2. We still choose Track 1 because first place rewards the *ceiling*, and Crucible's staged design bounds the downside: gates G0–G4 alone are a credible submission by 24 Nov. Switch triggers S1–S3 are defined in 02 §5.

## 4. Existing solutions and the research gap (details in 05)
- **Feature and bug benchmarks** (FeatureBench, FeatBench, SWE-smith, SWE-bench, R2E-Gym) *recover, mine or inject* tasks and validate them with F2P/P2P execution. None synthesises *new* features with per-requirement adequacy evidence.
- **Test-adequacy research** (MutGen, LLM mutants) shows that coverage is not adequacy (100% coverage with a 4% mutation score) and that mutation feedback improves tests. It has not been applied as a per-task certificate for generated benchmark tasks.
- **Harbor** provides `lint` (static), `check` (an LLM rubric), `analyze` (LLM trial triage), oracle and nop agents, and separate verifiers. It provides **no executable adequacy measurement**.
- **The gap:** an automated pipeline that emits new-feature tasks together with **executable, requirement-level validity evidence and execution-proven variation**.

## 5. Concepts considered (full list in 03)
- **Track 1:** Crucible (9.00) · Rule-Algebra executable spec (8.05, merged into Crucible) · Feature Ablation (7.50, kept as a fallback mode) · Multi-step evolution (7.25, P2 stretch) · Red-team hardening (6.75, folded into G9) · History mining (6.35, rejected) · Naive "LLM writes all" (5.10, our control arm).
- **Track 2:** CircuitSight (8.15) · EgressLens floor plans (8.00; our fallback if we switch) · TransitMap (7.60) · DocLayout (7.50) · GaugeRead (7.30) · ChartIntegrity (7.10; most crowded).

## 6. The winning concept in brief (full spec in 04)
`ingest → plan → forge (contract → blind implementer ∥ blind test author → reconcile) → certify (G0–G9) → package (Harbor) → variation → bench → report`

The headline experiment, **"What does certification buy?"**, runs the *naive* pipeline on the same seeds and measures its **false-acceptance rate** (the fraction of naive tasks whose tests accept a requirement-violating implementation) against Crucible's. No result is assumed in advance.

## 7. Why it should score highly

| Criterion | What we show |
|---|---|
| Implementation 25% | One-command pipeline on the supplied repo **and** a second repo; replayable toy run without an API key; pinned everything |
| Validity 25% | Per-task certificate: oracle ×3, nop, per-test F2P, P2P, kill matrix (RKR = 100%), mutation score, regression-adequacy score, independent solve |
| Variation 20% | ≥ 6 of 10 archetypes; footprint distance heatmap; cross-execution distinctness for rule variants; automatic duplicate rejection |
| Originality 15% | Requirement-level certification; dual-blind construction; published rejection funnel, cost ledger and limitations |
| Impact 15% | Agent benchmark separating configurations; naive-vs-certified experiment; a 6-minute demo built around one "kill shot" moment |

## 8. Technical architecture (full detail in 06)
- Python 3.12 · uv · Typer · Pydantic v2 · Harbor 0.26 CLI behind an adapter · Docker SDK for fast mutant loops · tree-sitter · Anthropic SDK through a cached, budgeted gateway · Jinja2 static report.
- Model routing:
  - Opus 5.5: contract and adjudication.
  - Sonnet 5.5: tests, near-misses (Batch API) and implementer agent.
  - Haiku 5.5: critics and summaries.
  - A *different* configuration for the independent solver.

## 9. Innovation and differentiation
**Genuinely ours:** the composition below, applied to automated *new-feature* task synthesis, with measured per-task evidence:
- per-requirement near-miss rejection;
- dual-blind construction with contract-cited adjudication;
- regression adequacy measured by sabotage;
- distinctness proven by cross-execution.

**Not ours, and stated as such:** mutation testing, F2P/P2P, N-version programming, characterisation tests, Harbor itself.

## 10. Validation strategy (full detail in 07)
- Hard gates plus reported continuous metrics. **No arbitrary composite score.**
- **Negative-control calibration:** planted flaws, each caught by its intended gate. This proves the pipeline is a detector and not a rubber stamp.
- Threshold calibration on the stand-in repo only.
- Wilson confidence intervals on experiment rates.
- A 10% hand audit of equivalent mutants, disclosed.

## 11. Live demonstration (full detail in 10)
Hook (UTBoost statistic) → a live run starts in the background → contract → dual-blind audit → **kill shot**: a near-miss wrong implementation is rejected by the test linked to R1 → sabotage caught by regression tests → `harbor view` with oracle 1 and nop 0 → variation heatmap → naive-vs-certified chart → honesty funnel → reveal the live run's certificate.

## 12. Technology stack
Python 3.12, uv, Typer, Pydantic v2, Harbor 0.26.0, Docker Desktop, docker-py, tree-sitter, pytest, coverage tooling for the repo's language, Anthropic Python SDK, Claude Code (through Harbor's `claude-code` agent), mini-swe-agent (second benchmark agent), Jinja2, gitleaks.

## 13. Execution roadmap (full detail in 08)

| Date | Milestone |
|---|---|
| 18 Nov | Harbor, Docker and verifier-artifact spike |
| 19 Nov | Explainer and ingest |
| **21 Nov** | **Walking skeleton** |
| **24 Nov** | **G0–G5** |
| 27 Nov | Batch run |
| **28 Nov** | **P0 complete** |
| 29–30 Nov | Benchmark and experiment |
| 1–2 Dec | Reports and reproducibility |
| **3 Dec** | **Freeze** |
| 4 Dec | Final run |
| **5 Dec** | **Submit** |

## 14. Top risks (full register in 09)
1. **Scope overrun.** Mitigated by strict P0/P1/P2 and freeze dates.
2. **Hostile supplied repo** (slow, flaky or exotic-language tests). Mitigated by test slicing, feature-test-only mutation and generic mutators.
3. **The LLM implementer fails on the real repo.** Mitigated by small features, Claude Code with escalation, and the ablation fallback.
4. The interface spec diverges from public Harbor.
5. A small API quota.

## 15. Information still needed from the organisers
1. The supplied repository: language, size, test command and runtime, licence, and whether git history is included.
2. The exact task interface spec: pinned Harbor version, mandatory fields, whether separate verifiers, artifacts and `.harborignore` are allowed, and whether `harbor lint`/`check` compliance is expected.
3. Target models (which coding agents or models must be evaluated) and **usage limits** during the build phase.
4. Submission format: repo link, video length, whether the PPT template is mandatory, and the deadline time zone.
5. Whether judges will execute the submission, and in what environment (Docker available?).
6. Confirmation that the FAQ answer on API keys is a typo, i.e. that keys must *not* be included.

## 16. Next step
Use `12_NEXT_IMPLEMENTATION_PROMPT.md` once the 19 Nov materials are in hand.

Before then (18 Nov):
- start Docker Desktop;
- install Harbor 0.26.0;
- run `hello-world` with oracle and nop;
- spike the separate-verifier diff-artifact flow;
- choose the stand-in repo.

---

## Self-critique: what could make this recommendation wrong
- **We may be overestimating how weak competitors' validation will be.** Strong teams who have read the Harbor docs might also run oracle and nop. Our edge then shrinks to G5–G8. That edge is still real but needs to be shown clearly.
- **Crucible's breadth is its own risk.** Ten gates are a lot for 17 days. G6–G8 might slip, and the plan is written so that their slipping still leaves a valid entry.
- **Near-misses and tests come from related models**, so correlated blind spots can make RKR look better than it is. Rule-based mutants and model diversity reduce this, but cannot remove it. We say so openly.
- **"Realism" is subjective.** Judges may prefer tasks closer to real product requests. We ground seeds in the repo's own domain, and G8 shows the tasks can be solved from the instruction alone.
- **Track 2 might be less crowded than we assume.** If the explainer shows Track 2 is where the organisers' interest lies, we should revisit the decision at the 20 Nov gate.
