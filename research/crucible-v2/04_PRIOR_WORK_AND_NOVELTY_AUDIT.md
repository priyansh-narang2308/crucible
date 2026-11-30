# 04 — Prior Work and Novelty Audit

**Rule for this document:** no "first", "novel" or "unique" claim unless the evidence below supports it. Where a gap is only *apparent* (we found nothing), we say "we found no prior work that…". That is a statement about our search, not about the world.

**Search scope.** We searched arXiv, ACL Anthology and GitHub between 17 and 18 Nov 2026 for:
- benchmark test adequacy, SWE-bench test augmentation, mutation testing with LLMs;
- feature-task generation;
- task-quality auditing (Terminal-Bench, Harbor).

Primary sources were read where marked [PAPER]. Others were read via abstract or README only, marked [ABS].

## 1. The closest prior work

| Work | What it does | Numbers we verified | Relation to Crucible |
|---|---|---|---|
| **SWE-ABS** (arXiv 2603.00520, ICML 2026; code `github.com/OpenAgentEval/SWE-ABS`) [PAPER/README] | For each SWE-bench instance it generates LLM **mutation patches** of the gold fix. An LLM judges equivalence. An agent writes tests that pass the gold patch and fail the mutants | Strengthened 50.2% of instances; rejected 19.71% of previously passing patches; top agent 78.80% → 62.20% | **Closest.** Same core idea (adversarial wrong implementations strengthen tests), applied to *existing* bug-fix instances. It works per instance, not per requirement. It has no holdout split, and it does not generate new tasks |
| **SWE-Mutation** (arXiv 2605.22175) [ABS] | A benchmark of **2,636 mutants** from 800 instances for evaluating LLM test generation. Each mutant must fail at least one F2P test; a self-play survival filter is applied | as stated | Uses mutants as the *evaluation target* of test generators. Crucible uses them as *evidence for a task* |
| **UTBoost** (ACL 2025, pp. 3762–3774) [PAPER] | GPT-4o test generator plus intramorphic testing against the gold patch, with manual review by 2 authors | Verified: 26/500 (5.2%) instances with insufficient tests; 92/584 (15.7%) passing patches wrong. Lite: 23/300; 170/599. Rankings changed for 40.9% of Lite and 24.4% of Verified entries. About $1.6 per instance | Motivation: shows that *real* benchmark tests are inadequate. No mutation; no new tasks |
| **FeatureBench** (arXiv 2602.10975) [PAPER] | Creates feature tasks by **ablating** existing features, located with a dynamic dependency trace. Uses F2P/P2P tests | 200 tasks, 24 repos; L1 averages 790 LoC and 62.7 F2P tests; best full-set result 12.5% | Closest *task generator*. Tests are the repo's own (pre-existing); no adequacy measure; reward-hacking mitigation is a prompt plus a regex |
| **FeatBench** (arXiv 2509.22237) [PAPER] | Mines features from release notes and PRs; LLM-written natural-language requirements | 157 tasks; 30 tasks human-reviewed; 73.6% of failures are regressions | Shows that regression checks matter and that LLM-written specs need review. No adequacy measure |
| **SWE-smith** (arXiv 2504.21798) [PAPER] | Injects bugs at scale (LM modify/rewrite, procedural, PR mirror); keeps patches that break at least one test | ~50k instances / 128 repos; 50.1% yield | Bugs, not features. Its procedural operators are a model for our *holdout* mutant generator |
| **MutGen** (arXiv 2506.02954) [PAPER] | Feeds mutation-testing feedback (PITest) into LLM test generation | 89.5% / 89.1% MS; case with 100% coverage but 4% MS | Evidence that coverage ≠ adequacy. Does not handle equivalent mutants; assumes the original is correct |
| **Terminal-Bench 2.0** (arXiv 2601.11868) [ABS + paper sections] | Crowd-sourced tasks; 3 reviewers; automated oracle and dummy-agent checks; adversarial exploit agent; LLM mistake checker | 89 of 229 tasks kept; top result 63% | The quality-assurance process Harbor descends from. Crucible's oracle and nop stages mirror it |
| **Benchmarks as Software** (arXiv 2611.08417) [ABS] | Audits Terminal-Bench 2.0 tasks with LLM auditors plus oracle reruns | 28/89 tasks had issues; 57% instruction–verification mismatch | Motivates our contract-example ↔ assertion trace (Q3) |
| **N-Version Programming with Coding Agents** (arXiv 2606.20158) [ABS + results] | Measures correlated failures across agent-written versions from one spec | 429 coincident failures vs 115.36 expected (z = 29.20); about 55% of cross-language pairs φ = 1 | Refutes "dual-blind = independent" (V1 Q2) |
| **RH SWE-bench** (Red Hat blog, 21 Oct 2026) [ABS] | Enterprise-specific synthetic SWE tasks | ~7% of synthetic tasks survived validation | Expect low yield; report the funnel honestly |
| **GateTruth** (arXiv 2608.12635) [ABS] | Mutation-gate audit for RTL designs | A hand-written equivalent-mutant exclusion list was unreliable | Supports "unresolved, never equivalent" |

## 2. Feature matrix

✔ = present; ◐ = partial; ✘ = absent, or not found in what we read.

| Capability | SWE-ABS | SWE-Mutation | UTBoost | FeatureBench | FeatBench | SWE-smith | TB2 | **Crucible V2 (planned)** |
|---|---|---|---|---|---|---|---|---|
| Generates **new** feature tasks on a given repo | ✘ | ✘ | ✘ | ◐ (ablates existing features) | ◐ (mines history) | ✘ (bugs) | ✘ (human-authored) | ✔ |
| Executable contract with examples shared with the agent | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✔ |
| Mutation / wrong-implementation adequacy evidence | ✔ | ✔ | ◐ (intramorphic) | ✘ | ✘ | ✘ | ◐ (exploit agent) | ✔ |
| Kill attribution **per stated requirement** | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✔ |
| Held-out wrong implementations, unseen by test repair | ✘ (not described) | n/a | ✘ | ✘ | ✘ | ✘ | ✘ | ✔ |
| Regression evidence classified by provenance | ✘ | ✘ | ✘ | ◐ (P2P) | ◐ (P2P) | ✘ | ✘ | ✔ |
| Verifier tamper resistance shown experimentally | ✘ | ✘ | ✘ | ◐ (prompt + regex) | ✘ | ✘ | ✔ (exploit agent) | ✔ (4-job matrix, `03`) |
| Evidence shipped inside the task package | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✔ |
| Scale | 500+ instances | 800 instances | 800+ instances | 200 tasks | 157 tasks | 50k | 89 | **~10–20 tasks** |

**Honest reading of the matrix:**
- Crucible is *much smaller* than every other row. Its contribution is **depth of evidence per task, plus a generation strategy**, not scale.
- The "✘" cells for others are as far as we read. SWE-ABS may use per-test or held-out analyses that we did not see in the abstract and README. The final write-up must say "to our reading".

## 3. Allowed claims (wording to use)

1. "Crucible generates new feature-development tasks on a supplied repository. Each task ships with an evidence report showing, **per stated requirement**, which tests reject a validated wrong implementation of that requirement."
2. "Test adequacy is measured on **held-out** wrong implementations that were never used to improve the tests. The full denominator is reported, and survivors are reported as *unresolved* rather than *equivalent*."
3. "Building on mutation-guided test strengthening (SWE-ABS; MutGen), Crucible applies the idea at *task-generation time* and attributes kills to requirements."
4. "We show experimentally that a naive pytest verifier accepts a wrong implementation that tampers with the test harness, and that Crucible's verifier rejects it (Harbor 0.26.0)."

## 4. Forbidden claims

| Claim | Why forbidden |
|---|---|
| "First to use mutation testing for benchmark tasks" | SWE-ABS, SWE-Mutation |
| "Tests are proven correct / complete" | Mutation adequacy is relative to the mutant population |
| "Equivalent mutants are filtered" | Finite probes cannot prove equivalence |
| "Independent generation guarantees correctness" | Correlated failures (N-version paper) |
| "Tasks are uncontaminated" | The base repo may be public. Only the *feature* is new |
| "Works on any repository" | Tier 1 supports Python/pytest. Say which languages were actually run |
| "Validated by Harbor's rubric" | `harbor check` is an LLM judge and was not executed |

## 5. What would make the contribution clearly stronger (if time allows)

- A **head-to-head on one shared input**: run Crucible's per-requirement audit on 3–5 FeatureBench-Lite tasks through the Harbor `featurebench` adapter (Tier 3). That would show that the evidence method generalises to tasks Crucible did not create.
- Report **what fraction of naive-pipeline tasks accept a held-out wrong implementation** (the M7 experiment). That is our analogue of UTBoost's "insufficient tests" rate, measured on our own generator.

## 6. Sources

See `13_UPDATED_SOURCE_REGISTER.md` for full URLs and access dates.
