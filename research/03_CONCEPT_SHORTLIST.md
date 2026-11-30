# 03 — Concept Shortlist

We generated thirteen concepts: seven for Track 1 and six for Track 2. One Track 1 concept (T1-G) is a deliberate *strawman*. It is the approach we expect most competitors to take, and we kept it as the baseline to beat.

Scores run from 1 to 10 on the official criteria. The weighted score is 0.25·Impl + 0.25·Valid + 0.20·Var + 0.15·Orig + 0.15·Impact. All scores are **[EI]**: our judgement, based on the research in 05. The risks are listed separately and are *not* folded into the score, so a high novelty score cannot hide an infeasible build.

---

## Track 1 concepts

### T1-A CRUCIBLE: contract-first, dual-blind synthesis with an executable certification gauntlet
1. **Pitch:** Generate new feature tasks from a structured behavioural contract, build the reference and the tests *blind to each other*, and emit only the tasks that come with executable proof of validity.
2. **Problem:** LLM-generated tasks often have tests that accept wrong implementations, or tests that just mirror the quirks of the reference.
3. **Why it matters:** UTBoost found 5.2% of SWE-bench Verified had insufficient tests even after 93-developer review. Terminal-Bench needed about 3 hours of human review per task.
4. **Innovation:** a *requirement-level adequacy certificate*. Every contract clause gets a near-miss implementation that violates only that clause, and that implementation must be rejected. This is combined with diff-targeted mutation, sabotage-based regression measurement, and N-version solvability checks.
5. **Architecture:** RepoIntel → Planner → Contract → (Implementer ∥ Test-author) → Reconcile → Gauntlet G0–G9 → Harbor package + certificate → Variation analytics → Benchmark.
6. **Technologies:** Python 3.12, Harbor 0.26, Docker, Claude API, tree-sitter, pytest (or the repo's own runner).
7. **Operation:** see 04 and 06.
8. **Correctness:** by execution only. Oracle = 1, Nop = 0, per-test F2P failure at baseline, a kill matrix, and P2P regression.
9. **Variation:** an archetype × integration-point planner, behavioural-footprint signatures, and distinctness matrices for rule variants.
10. **Repeatability:** pinned image digest and base SHA, seeds, cached LLM responses, and a 3× rerun flake gate.
11. **Demo:** a task is generated live, then a planted "inclusive-vs-exclusive threshold" bug is rejected by the exact test linked to requirement R3.
12. **Difference from existing work:** FeatureBench, SWE-smith and FeatBench recover or mine features or inject bugs. None of them synthesises *new* features with per-requirement adequacy proof.
13. **Difficulty:** high, but staged. Gates G0–G4 alone already make a valid baseline submission.
14. **Dependency risk:** the supplied repo's language and test speed; Docker; API budget.
15. **Failure causes:** slow test suites (mutation cost), equivalent mutants, LLM implementer failing on a complex repo.
16. **Scope:** 12–25 certified tasks across 6+ archetypes on the supplied repo, plus 1 stand-in repo.

| Impl | Valid | Var | Orig | Impact | **Weighted** |
|---|---|---|---|---|---|
| 8 | 10 | 9 | 9 | 9 | **9.00** |

### T1-B Feature Ablation Factory (FeatureBench-style)
- **Pitch:** remove an existing feature from the supplied repo and ask the agent to rebuild it. The original code is the reference, and the repo's own tests are F2P.
- **Validity:** excellent, because the reference is human-written and known to work.
- **Weaknesses:**
  - Not a *new* feature, which arguably misreads "new feature".
  - Contamination: if the repo is public, agents may remember it.
  - Variation is bounded by what the repo already contains.
  - It depends on the existing tests being rich enough.
- **Demo:** easy.
- **Originality:** low, since it is essentially FeatureBench.

| 9 | 9 | 6 | 5 | 7 | **7.50** |
|---|---|---|---|---|---|

### T1-C History Replay Miner (SWE-bench-style)
- **Pitch:** mine feature commits from the repo history and turn each one into a task.
- **Weakness:** it needs a git history with feature commits, and the supplied snapshot may have none (U-9). It is not generation. Contamination risk is high.

| 6 | 8 | 6 | 4 | 7 | **6.35** |
|---|---|---|---|---|---|

### T1-D Rule-Algebra / Executable-Spec Factory
- **Pitch:** model the business rules (eligibility, thresholds, precedence, state transitions) as a small DSL. Generate feature families by composing rules. The tests are **property-based differential tests** against an executable Python model of the spec, so the oracle is independent of the implementation.
- **Strengths:** very strong oracle and very strong variation, since rule composition is behavioural by construction.
- **Weaknesses:** only fits rule-heavy domains. Calling the implementation from the property tests is language-specific. The DSL has to be designed per repo domain.
- **Status:** **merged into Crucible as an optional "executable contract" mode** (P2) for rule-heavy features.

| 7 | 9 | 9 | 8 | 7 | **8.05** |
|---|---|---|---|---|---|

### T1-E Red-Team Hardening Loop
- **Pitch:** generate tasks, then let attack agents try to pass them without solving them (reward hacks, loopholes), and harden the tasks iteratively.
- **Strengths:** novel and directly mirrors Harbor's reward-hacking concerns.
- **Weaknesses:** expensive in agent runs, and the evidence is anecdotal unless done at scale.
- **Status:** **folded into Crucible** as G9 (leakage and hygiene), plus `harbor analyze` on benchmark trials.

| 6 | 8 | 5 | 8 | 7 | **6.75** |
|---|---|---|---|---|---|

### T1-F Feature-Evolution Multi-Step Tasks
- **Pitch:** use Harbor multi-step tasks, where step 1 implements a feature and step 2 extends it with an interacting rule. This measures how well agents continue their own work.
- **Strengths:** novel use of Harbor and strong "interaction" variation.
- **Weaknesses:** it doubles the certification work per task and is harder to explain.
- **Status:** **stretch goal (P2)** inside Crucible.

| 6 | 7 | 8 | 8 | 8 | **7.25** |
|---|---|---|---|---|---|

### T1-G (Strawman) "LLM writes everything"
- **Pitch:** one prompt produces the requirements, solution and tests; run oracle once.
- **Why we score it at all:** we expect this to be the median competitor. Crucible uses it as the **control arm** of its headline experiment ("what fraction of naive tasks accept wrong code?").

| 9 | 4 | 4 | 2 | 5 | **5.10** |
|---|---|---|---|---|---|

---

## Track 2 concepts

### T2-A CircuitSight: schematic reasoning with simulation ground truth
- **Pitch:** procedurally generate electrical schematics (switches, lamps, resistors, series and parallel networks). Ask "Which lamps light when S2 closes?", "Is there a short?", "What is the equivalent resistance?". Answers come from graph analysis and simulation of the netlist.
- **Validity:** strong. The netlist determines the answer, and a render check confirms every component and wire is visible and unoccluded.
- **Variation:** topology (series, parallel, bridge), state toggles, distractor wires, crossing-versus-junction ambiguity (a *real* perception challenge).
- **Weakness:** circuit VQA already exists (Circuit-MLLM, AMSbench, ElectroVizQA), so originality is moderate. It needs a VLM budget.

| 8 | 9 | 9 | 6 | 8 | **8.15** |
|---|---|---|---|---|---|

### T2-B EgressLens: floor-plan safety and accessibility reasoning
- **Pitch:** synthetic building floor plans with rooms, doors (including swing direction), blocked corridors, exits and stairs. Questions include "Shortest exit route from room R7 avoiding the blocked corridor", "How many doors must be passed?", "Which rooms have no second egress path?".
- **Ground truth:** geometry plus graph search on the generated plan.
- **Impact:** high. Building compliance and emergency planning, and AECV-Bench shows door and window counting is unsolved.
- **Weakness:** rendering realism (plans look synthetic), and the topology has to be unambiguous at the rendered resolution.

| 8 | 8 | 8 | 7 | 9 | **8.00** |
|---|---|---|---|---|---|

### T2-C TransitMap: route reasoning on synthetic metro maps
- **Pitch:** metro diagrams with colour-coded lines and interchanges. Questions on routes, minimum transfers and reachability, with graph ground truth.
- **Weakness:** colour-dependence, and VLMs may route textually from station labels. Lower originality.

| 8 | 9 | 7 | 6 | 7 | **7.60** |
|---|---|---|---|---|---|

### T2-D GaugeRead: industrial instrument panels
- **Pitch:** analog gauges, multi-needle dials and alarm thresholds; "Which gauges are in the red zone?".
- **Strengths:** exact ground truth and clear industrial-inspection impact.
- **Weakness:** variation is mostly perception precision, and the reasoning is shallow.

| 9 | 9 | 5 | 5 | 7 | **7.30** |
|---|---|---|---|---|---|

### T2-E DocLayout: synthetic invoices and forms with layout reasoning
- **Pitch:** generated documents with merged-cell tables and cross-references ("Which line item exceeds the PO limit stated in the footer?").
- **Strength:** relevant to Innodata's document-intelligence business.
- **Weakness:** it is OCR-dominated, so the questions risk becoming text-only.

| 8 | 8 | 7 | 6 | 8 | **7.50** |
|---|---|---|---|---|---|

### T2-F ChartIntegrity: misleading-chart detection
- **Pitch:** truncated axes, dual axes, area distortions; "Does the chart exaggerate the change?".
- **Weakness:** the organisers' own example is a chart, so this is the **most crowded idea** in the event.

| 9 | 8 | 6 | 4 | 7 | **7.10** |
|---|---|---|---|---|---|

---

## Ranking and shortlist

| Rank | Concept | Weighted | Main risk |
|---|---|---|---|
| 1 | **T1-A Crucible** | **9.00** | Supplied-repo dependency; implementation breadth |
| 2 | T2-A CircuitSight | 8.15 | Prior art reduces originality; VLM budget |
| 3 | T1-D Rule-Algebra | 8.05 | Domain-fit dependency (folded into T1-A) |
| 4 | T2-B EgressLens | 8.00 | Render ambiguity; VLM budget |
| 5 | T2-C TransitMap | 7.60 | Textual shortcuts |
| 6 | T1-B Ablation | 7.50 | Not new features; contamination |

**Top three per track for deep review (Part 5 of the brief):**
- Track 1: **T1-A Crucible**, T1-B Ablation, T1-D Rule-Algebra.
- Track 2: **T2-A CircuitSight**, T2-B EgressLens, T2-C TransitMap.

---

## Deep feasibility review of the finalists

### T1-A Crucible
- **Can it be built?** Yes. Every primitive exists: Harbor's oracle and nop agents, Docker, pytest, an LLM API. The novelty is in how they are composed and in the near-miss and mutation layer, which is a few hundred lines of Python plus prompts. **[EI]**
- **Source material:** the supplied repo plus one stand-in repo.
- **Independent correctness:** execution gates. LLMs *propose*; execution *decides*.
- **End to end:** yes. A one-task vertical slice is targeted for 21 Nov.
- **Generalisation:** archetype planning runs on any repo; we prove it on the supplied repo and a second repo.
- **Variation:** behavioural signatures and distinctness matrices.
- **Timeframe:** P0 is about 9 working days; see 08.
- **Single strongest differentiator:** the per-requirement **kill matrix**. It is visible, executable proof that tests catch missing or wrong behaviour.
- **Likely judge challenge:** "Your tests are still LLM-written. Why trust them?"
- **Our answer:** "We don't trust them; we measure them. Here are 214 deliberately wrong implementations, and here is the test that rejected each one. Here are the 9 that survived, and what we did about them."
- **Disproof attempt:** if the supplied repo's suite takes 10 minutes, mutation becomes expensive. Counter: run only the targeted feature tests against mutants (seconds) and run the full P2P suite only on the final reference and on sabotage mutants, using coverage-selected subsets. That works unless the suite cannot be sliced, which is unlikely. **[EI]**

### T1-B Ablation
- Buildable and very valid, but it fails the "new feature" spirit, and every team that has read FeatureBench could do it.
- **Kept as a fallback mode inside Crucible:** if the LLM implementer cannot work on the supplied repo, ablation tasks still produce certified packages, and the gauntlet applies to them too.

### T1-D Rule-Algebra
- A great oracle, but only for rule-heavy domains, and the supplied repo is unknown.
- **Merged into Crucible as an optional "executable contract".**

### T2-A CircuitSight
- Fully buildable on CPU in days. Validity is easy.
- The big unknowns are VLM access, and **originality against existing circuit benchmarks**. To stand out we would need minimal-pair counterfactuals, crossing-versus-junction perception probes and blind baselines, all of which are known techniques.
- **Likely judge challenge:** "How is this different from CircuitVQA-style work?" Our answer would be weaker.

### T2-B EgressLens
- High impact. The risk is the render-ambiguity work: door swings and thin walls at low resolution need a perceptual evidence check, such as rendering, then detecting, then comparing with the scene graph.
- **Disproof attempt:** if frontier VLMs score close to 100% on clean plans, the findings are dull, and we would have to add degradations, which raises the "artificial difficulty" critique.

### T2-C TransitMap
- Station labels let a model route by reading text alone. To stop that we would need label-free variants, which makes the task less realistic. **Rejected.**

---

## Elimination reasoning (summary)
- **T1-C** was eliminated because it depends on repo history that we probably won't get.
- **T1-E and T1-F** were folded into Crucible as gates or stretch goals.
- **T1-G** is not a candidate; it is our control arm.
- **T2-D and T2-F** were eliminated for low variation and originality (T2-F is also the most crowded idea).
- **T2-E** was eliminated because of the text-only shortcut risk.
- **The final choice between T1-A and the best Track 2 concepts is made in `02_TRACK_COMPARISON.md`.**
