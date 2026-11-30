# 18 — SWE-ABS: full read and correction of our differentiation claims (CRUCIBLE V2.1)

**Date:** Wed 18 Nov 2026.

**Sources read:**
- the full paper, arXiv 2603.00520v1 (28 Feb 2026), all sections;
- the repository `github.com/OpenAgentEval/SWE-ABS` at commit `26b4c736`.

This closes uncertainty U9 (`12`). It **corrects** `04` §1–§3, `01` §Novelty and `13` P1, which remain unedited. Where they conflict, this document wins.

## 1. What SWE-ABS actually does

**Stage I: coverage-driven test strengthening.**
- Program slicing over the gold patch finds the code that the existing tests leave unexercised.
- An agent writes tests that reach it.
- **Test decoupling** rewrites tests that overfit to the gold patch's incidental details.

**Stage II: mutation-driven strengthening.**
- LLM-generated mutants of the gold patch are filtered by two checks:
  - **issue relevance;**
  - **equivalence**, by majority vote of k = 3 LLM judges.
- For each mutant that the tests still accept, a targeted test is generated to kill it.
- When tests wrongly *reject* an equivalent mutant, the specific tests responsible (T_fn) are identified and relaxed. That is a **per-test false-rejection attribution**.

**Validation.**
- The LLM judge agreed with humans on 98% of 100 human-annotated mutants.
- The authors manually inspected **all 500 instances**. They found 53 with overfitting tests (a 10.6% false-negative rate) and corrected them.
- Two authors categorised 100 rejected patches.

**Evaluation on a held-out population.**
- 11,041 real SWE-bench Verified leaderboard patches. None was used during strengthening.
- **2,184 / 11,041 rejected (19.78%).**
- 251 / 500 instances strengthened (50.2%).

**Cost and models.** $4.98 per strengthened instance, using GPT-5 and GLM-4.7.

**Release.** HuggingFace datasets in which `test_patch` is replaced, plus per-instance pass/fail verdict JSON.

**Scope.** *Post-hoc strengthening of an existing benchmark's tests.* It does not generate tasks.

## 2. Our claims that were wrong or overstated

| Where (V2) | V2 claim | Correction |
|---|---|---|
| `04` §1 row, `13` P1, `01` L48 | "rejected **19.71%** of previously passing patches" | The paper's counts give **2,184 / 11,041 = 19.78%**. Quote the counts, not a rounded percentage. |
| `04` §1 row | "It has **no holdout split**" | **Wrong.** Its evaluation population (11,041 leaderboard patches) is held out from strengthening: those patches are natural agent outputs, never used to build tests. |
| `04` §2, "Held-out wrong implementations, unseen by test repair: ✘ (not described)" | ✘ | **◐ at least.** SWE-ABS holds out a *natural* population (real patches). What it does not hold out is a *synthetic* wrong-implementation set with a disjoint generator. Our distinction is narrower than V2 implied. |
| `01`, `04` (implicit) | SWE-ABS relies on an LLM equivalence judge **without independent validation** | **Wrong.** The judge was validated against humans (98% on 100 mutants), and all 500 instances were inspected by hand. |
| `04` (implicit) | SWE-ABS does not handle over-specification | **Wrong.** Test decoupling, together with T_fn relaxation for wrongly rejected equivalent mutants, is an explicit over-specification control. |
| `04` §2, "Kill attribution per stated requirement: ✘" | ✘ | **Still correct, but narrower.** SWE-ABS attributes *false rejections* to specific tests. It does not attribute *kills* to *stated requirements*, because SWE-bench issues have no enumerated requirement list. |
| `04` §2, "Evidence shipped inside the task package: ✘" | ✘ | **◐.** It ships per-instance verdict JSON alongside the strengthened tests. It does not ship a per-task certificate tying requirements → tests → wrong implementations. |
| `00`, `04`, `13` | "ICML 2026"; "top agent 78.80% → 62.20%" | **Not re-verified in V2.1.** The arXiv version we read is v1 (28 Feb 2026). Cite as arXiv until the venue is confirmed, and re-check the leaderboard figures before quoting them. |

## 3. Revised feature matrix row (replaces the SWE-ABS column of `04` §2)

| Capability | SWE-ABS (to our reading, full paper and code) | Crucible V2.1 (as executed on the FIXTURE only) |
|---|---|---|
| Generates new feature tasks | ✘ (strengthens existing instances) | ✔ planned. Packaging is executed; LLM generation roles are not yet built |
| Executable contract with examples shared with the agent | ✘ | ✔ (validator, instruction-contains-examples check) |
| Mutation / wrong-implementation evidence | ✔ LLM mutants, relevance- and equivalence-filtered | ✔ hand-written targeted twins, plus procedural mutants |
| Per-test attribution | ✔ of *false rejections* (T_fn) | ✔ per scenario, recorded for every twin and mutant |
| Kill attribution **per stated requirement**, with isolation | ✘ | ✔ (`attributed` only when no other requirement or regression fails; collateral is reported separately) |
| Held-out evaluation | ✔ natural patch population | ✔ synthetic, disjoint operator family, sealed → frozen → scored once (ledger-enforced) |
| Independent validation | ✔ human annotation (98% agreement) and full manual pass | ✘ not yet. The fixture review is self-authored and is labelled non-independent; it caps status at WEAK |
| Over-specification control | ✔ decoupling and T_fn relaxation | ◐ non-goals, alternative-reading review, CRR measured in doc 17 |
| Certification at generation time | ✘ | ✔ (fixture certificate) |
| Evidence packaged with the task | ◐ verdict JSON | ✔ planned (`evidence/` in package; certificate produced on the fixture) |
| Scale | 500 instances; 11,041 patches | 1 fixture task |

## 4. Allowed claims after correction

1. "SWE-ABS (arXiv 2603.00520) strengthens existing SWE-bench tests with coverage-driven and mutation-driven generation. It validates its equivalence judge against human labels and evaluates on 11,041 held-out leaderboard patches. Crucible applies related ideas **at task-generation time for new feature tasks**, and adds **per-requirement attribution with an isolation rule** and a **packaged certificate**."
2. "Unlike SWE-ABS, which validated at scale with human annotation, Crucible's evidence so far is from one fixture task with a non-independent review."
   - Required while true: until the supplied-repo run and an independent review exist.
3. "Crucible reports collateral kills separately and never counts them as detections of a requirement."

## 5. Forbidden claims (additions to `04` §4)

| Claim | Why forbidden |
|---|---|
| "SWE-ABS has no holdout" / "SWE-ABS lacks independent validation" | False (§2) |
| "First to attribute test failures" | SWE-ABS attributes false rejections to tests (T_fn) |
| "First to use held-out evaluation of test adequacy" | SWE-ABS's leaderboard-patch evaluation is held out |
| Any priority claim on per-requirement attribution beyond "to our reading of [list]" | We have not surveyed all prior work. Priority is not established |
| "Our holdout is stronger than SWE-ABS's" | They are different kinds of population, synthetic versus natural. Neither is stronger in general. SWE-ABS's is arguably more realistic |

## 6. Consequence for the design

- **B2** in doc 17 is defined as an SWE-ABS-*style* strengthener (mutants plus test-to-kill, no contract). This makes the headline experiment answer the question a judge familiar with SWE-ABS would ask: **what do contracts and requirement attribution add beyond mutation strengthening?**
- SWE-ABS's T_fn idea maps directly onto our `collateral` / `misattributed` classes. A wrong-twin result that is `misattributed` flags tests that may encode the wrong requirement. In Tier 2 this should feed the repair loop, as SWE-ABS's relaxation step does.
