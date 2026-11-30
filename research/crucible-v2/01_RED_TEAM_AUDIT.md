# 01 — Red-Team Audit of the V1 Dossier (`research/00–12`)

**Scope.** Every claim in V1 that the design depends on was re-tested against three kinds of evidence:
- the Harbor 0.26.0 source and docs;
- the executed spikes (`03`);
- the primary papers (`04`).

**Labels:**
- **[EX]** executed
- **[SRC]** source read
- **[DOC]** documentation
- **[PAPER]** primary paper
- **[EI]** our inference
- **[UV]** unverified

**Format.** Each question gives six things:
- **Original design**: what V1 said, with the file it is in.
- **Failure mode**: why it may fail.
- **Evidence**.
- **Correction**.
- **Complexity**: S (< ½ day), M (½–2 days), L (> 2 days).
- **Essential or optional**: E (essential) or O (optional).

## Verdict in one paragraph

V1 picked the right *battlefield*: executable evidence that tests detect wrong behaviour, which rubric criterion 2 scores directly. But it overstated three things:
1. **Independence.** "Dual-blind" generation does not make its outputs independent.
2. **Equivalence.** Finite-probe agreement was called "equivalent".
3. **Novelty.** SWE-ABS, an ICML 2026 paper, already uses LLM mutants to strengthen SWE-bench tests, and V1 did not cite it.

V1 also proposed a transfer mechanism (a "diff artifact") without checking it. The obvious Harbor-native alternative, a working-tree directory artifact, **silently truncates the tree when it meets an absolute symlink [EX]**.

None of these are fatal, but together they require a **structural simplification**: fewer gates, a different source of independence, honest denominators, and a hardened verifier. The redesign is in `05` and `07`.

---

## Q1. Is Crucible differentiated?

**Original design.** "Executable adequacy evidence is rarer, harder to copy in 17 days, and directly scored" (`02_TRACK_COMPARISON.md` §4). "Harbor … provides no executable adequacy measurement" (`00` §Harbor). The novelty table in `05`/`11` listed UTBoost, FeatureBench, FeatBench, SWE-smith and MutGen, but **not** SWE-ABS or SWE-Mutation.

**Failure mode.** A judge who knows the 2026 literature will see "mutation testing for benchmark tests" as established, not new. Any "first" claim becomes a credibility risk.

**Evidence [PAPER]:**
- **SWE-ABS** (arXiv 2603.00520, ICML 2026; `github.com/OpenAgentEval/SWE-ABS`) works per instance:
  - it generates LLM mutation patches;
  - an LLM judges equivalence;
  - an agent writes tests that pass the gold patch and fail the mutants.
  - On SWE-bench Verified it strengthened 50.2% of instances, rejected 19.71% of previously passing patches, and dropped the top agent from 78.80% to 62.20%.
- **SWE-Mutation** (arXiv 2605.22175) builds a benchmark of 2,636 mutants from 800 instances to evaluate LLM test generation.
- **UTBoost** (ACL 2025) augments tests with an LLM test generator and intramorphic testing.
- **Terminal-Bench** (arXiv 2601.11868) already uses oracle runs, no-op runs and an adversarial exploit agent.

**What remains defensible [EI]** (based on what we read; the SWE-ABS paper body is only partly read, `12` U9):
- none of these *generate new feature tasks* and certify them at generation time;
- none attribute kills **per requirement**;
- none hold out a mutant set that was unseen during test repair;
- none separate regression evidence by provenance;
- none ship the evidence inside the Harbor task package.

Each of these is an *integration and evaluation-design* contribution, not a new algorithm.

**Correction:**
- Reposition from "mutation-certified tasks (novel)" to **"a generator whose every task ships with falsifiable, held-out evidence that its tests reject wrong implementations of each stated requirement"**.
- Cite SWE-ABS as the closest prior art and say exactly what differs (`04`).
- Remove every "first" claim.

**Complexity:** S. **E**.

## Q2. Does dual-blind generation give meaningful independence?

**Original design.** The reference implementation and the tests are produced by separate prompts (and possibly separate models) that cannot see each other. Agreement between them was treated as evidence that both match the contract (`04`/`05` pipeline; `07` §4 "near-misses from a different model").

**Failure mode:**
- Both writers read the *same* natural-language contract. Whatever is ambiguous or wrong in the contract is inherited by both: a **common-mode failure**.
- Agreement then shows that two writers made the same reading, not that the reading is correct.
- Same-family models share training data and priors, which raises the correlation further.

**Evidence [PAPER]:**
- Ron, Baudry & Monperrus, *N-Version Programming with Coding Agents* (arXiv 2606.20158): 429 coincident failures against 115.36 expected under independence (z = 29.20), and about 55% of cross-language pairs had φ = 1. Their versions were built from one specification, which is the same set-up as V1's dual-blind.
- Knight & Leveson (1986) found the same for human N-version programming.

**Correction:**
1. **Drop "independence" as a claim.** Keep separation of information only as an **information-flow policy**:
   - the test writer never sees the reference;
   - the reference writer never sees the hidden tests;
   - the evaluated agent sees neither.
   The policy stops one artifact being *fitted* to another. It does not create independence (`05` §B).
2. **Move the source of trust** to things that do not share the contract's blind spot:
   - (a) an **executable contract** whose examples are concrete input/output pairs, so a reviewer checks *values*, not prose;
   - (b) an **independent review step**: a different model plus a human spot-check sample, recorded;
   - (c) a **held-out** set of wrong implementations that the test-repair loop never saw (Q6).
3. When the two writers *disagree*, treat it as a **contract-ambiguity detector**: a cheap and useful signal. When they agree, treat it as non-evidence.

**Complexity:** M. **E**.

## Q3. Can code and tests share the same misunderstanding of an ambiguous contract?

**Original design.** An ambiguity lint plus dual-blind generation (`04` G0; `05`).

**Failure mode.** Yes, they can (Q2). Typical ambiguities:
- boundary inclusivity: whether a threshold uses `>` or `≥`;
- rounding mode;
- the order in which multiple rules apply;
- error type versus return value;
- what happens to state after an error.

Both writers resolve these the "natural" way, so tests pass, the task looks certified, and an agent that reads the prose differently is **failed for a defensible reading**. That is exactly the "instruction–verification mismatch" class.

**Evidence [PAPER]:** *Benchmarks as Software* (arXiv 2611.08417) found that 28 of 89 Terminal-Bench 2.0 tasks had issues, and 57% of those were instruction–verification mismatches. FeatBench requirements are LLM-generated natural language, and only 30 tasks were human-reviewed.

**Correction:**
1. **Contract clauses must be decided by examples.** Every rule has:
   - at least one positive example;
   - at least one negative example;
   - at least one *boundary* example with a concrete expected value.
   These examples are **copied verbatim into `instruction.md`**, so the agent sees the same disambiguation the tests enforce.
2. An **alternative-reading probe**: a separate prompt is asked to "list every other reasonable reading of clause R_i". For each reading:
   - it either becomes a new example in the contract (resolved), or
   - the clause is marked **ambiguous**, and the task is repaired or rejected.
   The alternative readings are stored as evidence.
3. A **hidden-test-to-instruction trace**: every hidden assertion cites the contract example or rule it enforces (`05` §C). An assertion that cites nothing is rejected, which is the same idea as Harbor's `harbor check` criterion "behavior_in_task_description" [SRC `default-rubric.toml`].

**Complexity:** M. **E**.

## Q4. Are requirement-specific near-misses valid?

**Original design.** "A near-miss implementation violating *only* R_i", validated as "behaviourally different from P_ref on probes" (`07` §1, RKR).

**Failure mode.** A generated near-miss can be invalid in four ways:
- (a) it is actually **allowed by the contract**: the tests reject a correct implementation, so the task is over-specified;
- (b) it violates **several** requirements, so it says nothing about R_i;
- (c) it **crashes or fails to import**, which is trivially killed and proves nothing;
- (d) it differs from P_ref only on inputs the contract does not constrain.

Being "different from P_ref on probes" excludes none of (a), (b) or (d).

**Evidence [EI]:**
- MutGen [PAPER] reports a case with 100% line and branch coverage but only a 4% mutation score (HumanEval-Java id_81). Syntactic difference and behavioural relevance come apart.
- SWE-ABS needed an LLM equivalence judge for exactly this reason.

**Correction.** A near-miss for R_i is **valid** only when all four conditions hold (`05` §C):
1. It **imports and runs**: no collection, syntax or import error.
2. It **passes the positive witnesses of every R_j, j ≠ i**. These are the scenarios tied to the other requirements, run against the *contract oracle*.
3. It **fails a contract example of R_i**: there is a concrete input, *taken from the contract*, where its output differs from the contract's expected value. This is a *contract* violation, not merely a difference from P_ref.
4. On a sample, an **independent reviewer** records "the contract forbids this behaviour". Unreviewed near-misses are counted separately.

A near-miss that fails condition 2 is reclassified as **multi-requirement** and excluded from per-requirement statistics.

**Complexity:** M. **E**.

## Q5. Can a mutant be rejected because of the wrong requirement?

**Original design.** A kill matrix of tests × mutants, with "≥ 1 feature test fails" as a kill (`07` §1).

**Failure mode.** A near-miss intended to break R3 might also break shared code, so that a test written for R1 fails while R3's test passes. V1 would count that as "R3 killed". **The test suite for R3 could be completely missing and the requirement kill rate (RKR) would still be 100%.**

**Evidence [EI]:** this follows from the definition. Because every hidden test is tagged with requirement IDs [V1 traceability gate G7], the failure is detectable. The tags were just never used for attribution.

**Correction.** Use an **attributed kill**. Near-miss *m* for R_i is killed-for-R_i only if *both* hold:
- (a) at least one test tagged R_i fails on *m*;
- (b) every test tagged only with other requirements (R_j, j ≠ i) passes on *m*.

If (a) holds but (b) does not, the result is **collateral**: reported, but it does not count for R_i. If only other requirements' tests fail, the result is a **misattributed kill**. That is a defect signal: R_i's tests are blind, and the task needs repair.

Per-requirement status is always one of: `attributed`, `collateral-only`, `survived`, `invalid-mutant`, `unreviewed`.

**Complexity:** S once tests are tagged. **E**.

## Q6. Does a high mutation score establish test quality?

**Original design.** MS = killed / (generated − build_failed − equivalent), with a threshold of ≥ 0.80 and "equivalent" decided by agreement on N probes (`07` §1).

**Failure mode:**
1. **Circularity and overfitting.** Tests are repaired until they kill the mutants they were shown, so a score measured on the same mutants is inflated. This is training-set accuracy.
2. **"Equivalent" by finite probes is not equivalence.** The probes are LLM-generated from the same contract (Q2), so they share its blind spots. A surviving non-equivalent mutant gets relabelled "equivalent" and silently leaves the denominator.
3. **The score depends on the population.** 0.8 against trivial operator mutants and 0.8 against semantic LLM near-misses mean different things.
4. **It does not cover missing features.** Mutants perturb code that exists. A requirement the reference never implemented produces no mutants.

**Evidence [PAPER]:**
- MutGen: a 4% mutation score with full coverage, and equivalent mutants left unhandled.
- GateTruth (arXiv 2608.12635): a hand-written equivalent-mutant exclusion list proved unreliable.
- SWE-ABS uses an LLM equivalence judge, and so is also not proof-based.

**Correction:**
- **A discovery/holdout split.** Two generators that are disjoint by construction:
  - a procedural AST operator set;
  - a different-model LLM generator with a different seed.
  Repair may use discovery only. **Holdout is scored once, after the freeze.**
- **Full denominators.** Report `generated`, `invalid (no-build, no-import)`, `killed (attributed)`, `killed (collateral)`, `survived`, and `unresolved` (survivors that probes could not distinguish).
- **Never use the word "equivalent".** Survivors are `unresolved`, and their count stays visible. A sample is reviewed by hand and disclosed.
- Pair the score with **requirement coverage**: every R_i needs at least one valid attributed near-miss. Mutation score is reported, never thresholded alone.

**Complexity:** M. **E**.

## Q7. Can regression sabotage preserve existing bugs?

**Original design.** Regression adequacy (RA) = killed / valid sabotage mutants injected into existing code inside the feature footprint, scored by the pass-to-pass (P2P) tests. When RA < τ, "characterisation tests are added" (`07` §1, G6).

**Failure mode.**
- A characterisation test asserts *observed* behaviour, which includes existing bugs. Adding one to the hidden suite **fails any agent that incidentally fixes a bug**: a false negative.
- It also encourages tasks to fossilise defects.
- Sabotage mutants of untested code are often "killed" only by broad crashes, which says nothing about the specific behaviour.

**Evidence [PAPER]:** FeatBench found that 73.6% of failures are *regressions* ("aggressive implementation"). Regression checking matters, but its oracle must be trustworthy.

**Correction.** Classify every regression obligation by **provenance**:
- `existing-test`: from the repo's own suite, which carries the maintainers' intent;
- `documented`: from a docstring, README or type contract, with the evidence quoted;
- `observed-only`: a characterisation of current behaviour.

`observed-only` obligations are **never** in the reward-bearing hidden suite unless a reviewer marks them "intended". They are reported as an *advisory* regression signal. Regression adequacy is reported per provenance class.

**Complexity:** M. **E** for the classification. Sabotage-based RA itself is **O** (Tier 2).

## Q8. Do the variation metrics show behavioural diversity?

**Original design.** Footprint distance = 1 − Jaccard similarity of the touched files and functions and the coverage-linked tests. Distinctness = cross-execution failure (`07` §1).

**Failure mode.** Footprint is *structural*:
- two tasks can edit the same function with completely different behaviours (low distance, high diversity);
- two tasks can touch disjoint files and add the same kind of rule (high distance, low diversity).

Rubric criterion 3 is about "behaviour, rules or interactions, not just names".

**Evidence [EI]:** follows from the definition. The rubric text is in `research/01` §5.

**Correction.** Give each task a **behavioural profile**, computed from the *contract*, not from text similarity:
- requirement kinds (validation rule, computation, state transition, ordering or precedence, error handling, I/O format, interaction between rules);
- the interfaces touched (public symbols);
- the state model (stateless or stateful);
- the number of interacting rules;
- the existing-feature interactions (regression obligations by provenance).

Variation is reported as the **coverage of this taxonomy** across the dataset plus pairwise profile distance. Footprint distance stays as a secondary structural metric. Cross-execution is used only where valid (Q9).

**Complexity:** S–M. **E** (criterion 3 is 20%).

## Q9. Is cross-task test execution valid?

**Original design.** "A is distinct from B if A's tests fail on B's reference, or vice versa" (`07` §1).

**Failure mode.** If B does not define A's interface, A's tests fail with `ImportError`/`AttributeError`, and V1 counts that as "distinct": a **trivial positive**. Nearly every pair would look distinct.

**Evidence [EI]:** follows from how pytest reports collection and import errors. Collection errors show up in JUnit as `error`, not `failure`.

**Correction.**
- Cross-execute only **interface-compatible** pairs, where all symbols A's tests import resolve in B's reference.
- Classify each outcome: `incompatible` (not counted), `error` (excluded), `assertion-fail` (behaviourally distinct), `pass` (behaviourally overlapping on A's witnesses).
- Report the compatible-pair count. If it is small, say so. A small count is expected for *new* features with distinct interfaces, and is itself evidence of non-overlap.

**Complexity:** S. **O** (Tier 2).

## Q10. Can the pipeline operate on an unfamiliar repo?

**Original design.** "Language-agnostic design; Python and JS/TS first-class", plus a second repo with "no code changes" (`01` U-1; `07` §6).

**Failure mode:**
- The supplied repo is **still unknown** (U-1; explainer on 19 Nov).
- Mutation operators, test runners, JUnit parsing and the "protected test paths" list are all language-specific. Supporting two languages first-class in 17 days, alongside everything else, is not realistic.
- The real risks are environment build failures, slow or flaky suites, and network-dependent tests.

**Evidence:**
- [EX] Upstream hello-world failed only because its verifier installed tools at verify time.
- [PAPER] RH SWE-bench (Red Hat) reported that only about 7% of synthetic tasks survived validation in an enterprise setting.

**Correction:**
- A **repo profile** stage with explicit *unsupported* exits: it detects the language, test command, runtime and flakiness, and stops with a diagnostic instead of producing bad tasks.
- **Python and pytest are Tier 1.** A second language is Tier 3, unless the supplied repo forces it, in which case that language becomes Tier 1 *instead*.
- Language-specific parts sit behind a small `LanguageAdapter` interface: `discover_tests`, `run_tests → junit`, `mutate(file) → patches`, `protected_paths`.
- The "second repo" must be a real third-party repo labelled as such, never a hand-made fixture presented as one.

**Complexity:** M. **E**.

## Q11. Can Harbor execute the tasks reliably?

**Original design.**
- Harbor 0.26.0, separate verifier, a "diff artifact", a `network_mode="allowlist"` comment saying it "auto-allows inference host [VF]" (`06`).
- `metric.py` for aggregation.
- Harbor `check`/`analyze` used as gates.

**Failure modes, with evidence:**

| V1 assumption | Reality | Evidence |
|---|---|---|
| A directory artifact of the work tree is a safe transfer | One absolute symlink aborts collection, a partial tree is delivered, and the trial is graded: **silent false negative** | [EX] `jobs/xfer-good-naive`; [SRC] `artifact_handler.py:344` |
| "Absolute symlinks are skipped" | Contradicted at 0.26.0 | [DOC] `separate-verifier.mdx` vs [EX] |
| Inference host is auto-allowed under allowlist | Only for installed agents, with a resolvable endpoint and no `--allow-agent-host` override | [SRC] `trial/trial.py` ~L300–365 |
| `metric.py` aggregates local runs | Ignored for local datasets; used only for registry packages | [EX] `jobs/ds-metric*`; [SRC] `job.py` ~L905–920 |
| Verifier can install dependencies | Upstream example timed out doing exactly that | [EX] `hw_oracle.log` |
| Overlapping artifact declarations are harmless | Marked skipped; **regrade refuses** the trial | [EX] `regrade.log` |
| A naive pytest verifier is enough | Wrong implementation + `conftest.py` + reward-file write → **reward 1** | [EX] `jobs/m-tamper-naive` |
| Harbor API is stable | Minor bumps (0.x) may break; releases roughly biweekly | [DOC] release policy |
| Telemetry not considered | On by default; sends to PostHog | [DOC] `telemetry.mdx` |

**Correction.** Use the design forced by the spikes (`03` §Summary):
- collect-hook patch into `/crucible_out`;
- a hardened `test.sh`;
- a `no-network` verifier with baked-in dependencies;
- metrics computed offline;
- Harbor pinned to `==0.26.0` with the commit recorded;
- `HARBOR_TELEMETRY=off`;
- `harbor check` and `analyze` treated as **advisory**, never as gates.

**Complexity:** M (mostly done in the spikes). **E**.

## Q12. Can it run within the hardware, disk and API constraints?

**Original design.**
- Run the full G0–G9 pipeline per task, including G8 (an independent agent run per task) and N-probe equivalence testing.
- 15–20 seeds × 2 arms for the experiment.
- `-n 4` concurrency.
- Budget "U-3 dependent".

**Failure mode:**
- The Docker VM has **7.75 GiB / 10 CPUs** [EX], and the user's unrelated containers are running.
- Each Harbor trial carries about 35 s of fixed overhead [EX]. 300 mutants × 15 tasks as Harbor trials would be about 44 h.
- An agent run per task per attempt costs real money (US$0.3–3 per run [EI], depending on model and repo).
- No budget is configured yet.

**Correction:**
- **Mutation and near-miss runs never go through Harbor trials.** They run as one warm container per task with a `docker exec` loop, and JUnit output per run.
- Harbor is used for:
  - oracle runs (×2);
  - nop runs (×1);
  - regrade replay of a **small holdout sample** (to prove that the real verifier agrees with the fast loop);
  - real-agent runs, but only for the benchmark.
- **Hard cost controls:**
  - a ledger with a per-stage budget;
  - Batch API for non-interactive generation (−50% [DOC Anthropic pricing]);
  - Haiku for classifiers;
  - Sonnet or Opus only for contract and reference writing.
- Concurrency: `-n 2` measured, then raised only if the supplied repo allows it.

**Complexity:** M. **E**.

---

## Other V1 errors found

| # | V1 statement | Correction | Source |
|---|---|---|---|
| E1 | UTBoost numbers cited from a summary | Verified from the PDF:<br>• **Verified:** 26/500 insufficient (5.2%); 92/584 passing patches wrong (15.7%)<br>• **Lite:** 23/300 (7.7%); 170/599 (28.4%)<br>• Leaderboard rank changes: 40.9% Lite, 24.4% Verified | UTBoost, ACL 2025, pp. 3762–3774 |
| E2 | "Source" citations used a post-release `main` checkout | Pinned to tag `v0.26.0` = `3cb6273…` | `03` §0 |
| E3 | Gate G8 "independent agent solves, k ≤ 2" was a hard gate | A failed agent run cannot separate "hard" from "broken", and `harbor analyze` is an LLM judge. Make it **advisory evidence**, not a gate | [EI] |
| E4 | G1 "baseline identical ×3" + G2 "oracle ×3" | Oracle ×2 is enough given determinism checks. Treat timeouts as *inconclusive* (`AgentTimeoutError` gives a **valid** reward of 0 [EX]) | `03` Spike 5 |
| E5 | 10 gates (G0–G9) | Too many concepts for a 6-minute demo. Collapsed to **4 certification stages + 1 packaging check** (`05`) | [EI] |
| E6 | Toy repo replay as "reproducibility proof" | Keep it, but label it as a **fixture**. Reproducibility on the *supplied* repo needs recorded LLM responses for that repo | [EI] |
