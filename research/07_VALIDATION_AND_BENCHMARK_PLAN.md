# 07 — Validation and Benchmark Plan

There are three layers of validation:
1. **Task validity.** Every generated task is checked with gates G0–G9.
2. **Pipeline validity.** We check that Crucible itself works: its own tests, plus *calibration* runs that show the gates catch known-bad tasks.
3. **Benchmark impact.** We check that the dataset is useful for evaluating agents.

Every metric has a definition, a way to measure it, a failure condition and the evidence artifact that is saved.

---

## 1. Metric definitions (no undefined scores)

| Metric | Definition | Measurement |
|---|---|---|
| **Oracle pass** | Harbor reward when `-a oracle` runs `solution/solve.sh` | `harbor run -p task -a oracle`, 3 runs |
| **Nop fail** | Harbor reward with `-a nop` (the agent does nothing) | `harbor run -p task -a nop` |
| **F2P validity** | The fraction of feature tests that **fail on the base repo** and **pass on P_ref** | Per-test results from the CTRF/JUnit report. Must be 100%. A test that passes on base is reclassified as P2P or removed |
| **P2P integrity** | The fraction of baseline-passing, non-flaky tests that still pass on P_ref | Full or coverage-selected suite. Must be 100% |
| **Flake rate** | The fraction of tests whose outcome changes across 3 identical runs | Baseline ×3. Flaky tests are excluded and listed |
| **Mutation score (MS)** | killed / (generated − build_failed − equivalent) over **diff-targeted** mutants of P_ref, scored with the feature tests | Mutator → sandbox → per-mutant verdict. Reported raw and filtered |
| **Equivalent-mutant filter** | A mutant counts as *equivalent* if, on N_probe differential probe inputs (LLM-generated from the contract and executed), its observable outputs equal P_ref's | Probe harness. **Limitation: this is heuristic**, and we audit a 10% sample by hand and disclose the result |
| **Requirement kill rate (RKR)** | The fraction of requirements R_i for which a near-miss implementation violating *only* R_i is rejected by ≥ 1 feature test | Near-miss patches are first validated as *behaviourally different* from P_ref on probes. Target: 100% |
| **Kill attribution** | For each killed mutant or near-miss, which tests fail | Kill-matrix CSV (rows: mutants; columns: tests) |
| **Regression adequacy (RA)** | killed / valid sabotage mutants, where sabotage mutants are injected into **pre-existing code inside the feature's footprint**, on top of P_ref, and scored by the P2P set | Sabotage generator plus the coverage map |
| **Traceability** | Every test is tagged with ≥ 1 R-ID, and every R-ID is covered by ≥ 1 test | Static parse of test tags. Must be complete |
| **Independent solvability** | Whether a different model or agent, given only `instruction.md`, earns reward 1 | Harbor run. Failures are triaged with `harbor analyze` (task specification vs agent fault) |
| **Footprint distance** | 1 − Jaccard similarity of the footprint sets {touched files/functions ∪ coverage-linked existing tests} between two tasks | Computed from patches plus the coverage map |
| **Distinctness** | For two tasks A and B that share an interface: A is distinct from B if A's tests fail on B's reference *or* B's tests fail on A's reference | Cross-execution matrix |
| **False-acceptance rate (FAR)** | The fraction of tasks (naive or certified) whose tests accept ≥ 1 validated near-miss | Headline experiment, §4 |

**Composite score?** **No.** A weighted "quality score" would require weights we cannot justify. We use **hard gates** for pass/fail plus **reported continuous metrics** (MS, RA, RKR, footprint distance). That is honest, and it is what the rubric asks for ("evidence", not opinions). Thresholds are configurable and are reported with every dataset.

Initial thresholds:
- RKR = 1.0
- MS ≥ 0.80 (filtered)
- RA ≥ 0.70, or else characterisation tests are added
- Flake = 0 on the selected tests

We will **calibrate** these on the stand-in repo before the final run, and we will not tune them on the final dataset.

## 2. Per-gate validation spec

| Gate | Success | Test procedure | Expected output | Failure condition | Reproduce | Evidence saved |
|---|---|---|---|---|---|---|
| G0 | No lint errors; identifiers in tests ⊆ instruction ∪ repo symbols | `harbor lint --json --extend-select ALL`; AST identifier extraction | `lint.json` empty, `identifiers.json` | Any rule hit; an unexplained identifier | `crucible certify --gate G0` | `evidence/lint.json` |
| G1 | Image builds; baseline is identical ×3 | Docker build from the pinned digest; 3 suite runs | `baseline.json` | Build error; non-deterministic results (flaky tests are quarantined, not failed) | `crucible ingest` | `repo_profile.json` |
| G2 | Reward 1 ×3 | Harbor oracle | 3 job dirs | Any reward ≠ 1 | `harbor run -p … -a oracle` | job dirs and `result.json` |
| G3 | Reward 0; 100% F2P fail on base | Harbor nop, plus a direct per-test run on base | nop job; `f2p_base.json` | Reward ≠ 0; any feature test passes on base | `harbor run -a nop` | same |
| G4 | 100% P2P pass on P_ref | Suite on P_ref | `p2p.json` | Any P2P failure | `crucible certify --gate G4` | `p2p.json` |
| G5 | RKR = 1; MS ≥ τ; stubs killed | Mutants, near-misses and stubs in the sandbox | `kill_matrix.csv` | A requirement left unkilled after repair; MS < τ | `crucible certify --gate G5 --seed 42` | kill matrix, mutant patches, probe logs |
| G6 | RA ≥ τ_RA (after characterisation repair) | Sabotage on P_ref | `sabotage.csv` | RA < τ after repair | `--gate G6` | csv and patches |
| G7 | Traceability complete | Static tag parse; `harbor check` (advisory) | `traceability.md`, `check.json` | Untraced test; untested requirement | `--gate G7` | both |
| G8 | Reward 1 from an independent agent (k ≤ 2 attempts) | Harbor run with another model or agent | job dir, `analyze.json` | Fail plus a "spec" verdict → repair or reject. Fail plus an "agent" verdict → keep, labelled hard | `harbor run -a claude-code -m …` | job dir |
| G9 | 1 commit in history; canary present; tests and solution absent from the agent image; separate verifier | Inspect the image (`git rev-list --count HEAD`, file scan) | `leakage.json` | Any violation | `--gate G9` | `leakage.json` |

## 3. Pipeline-level validation (proving Crucible itself works)

### 3.1 Unit and integration tests (pytest, run in CI and by `make verify`)
- Schema round-trips; ambiguity-lint rules (table-driven cases); the mutator produces syntactically valid mutants on fixture files (Python, JS); the patch application and diff-artifact flow; the certificate computation is a pure function of the stored evidence (golden tests).
- **Toy repo fixture** (about 300 LoC, inside our repo): a full end-to-end run with the LLM gateway in **replay mode** from cached responses. It needs no API key and runs in under 5 minutes. This is our reproducibility proof for judges.

### 3.2 Gate calibration with known-bad tasks (negative controls)
We deliberately build flawed tasks and show that each gate catches its flaw:

| Planted flaw | Expected catching gate |
|---|---|
| A test that asserts `True` | G3 (passes on base) and G5 (kills nothing) |
| A missing test for requirement R3 | G5 (R3 near-miss survives) and G7 |
| A reference that breaks an existing feature | G4 |
| A test that checks an unspecified output format | G8 / G7 (the independent solution fails; analyze says "spec") |
| Solution copied into the agent image | G0 (`agent-image-test-leak`) and G9 |
| A flaky test (time-dependent) | G1 / G2 (rerun mismatch) |
| A duplicate task reworded | Variation distinctness (cross-pass) |

**Evidence:** `calibration/REPORT.md`, a table of flaw → gate → result. **This shows the pipeline is a working detector and not a rubber stamp.**

## 4. Headline experiment: naive vs certified (P1)

- **Design:** for the same 15–20 seeds, generate (a) naive tasks, where one LLM call produces the instruction, solution and tests and only the oracle and nop checks are applied, and (b) Crucible-certified tasks.
- **Measurement:**
  - **FAR** for both arms: run every requirement near-miss (validated as behaviourally distinct) against each arm's tests.
  - The rate of tests that pass on base.
  - Spec–test misalignment through G8.
  - Optionally, agent pass rate on both versions of the same feature.
- **Hypothesis (not a claim):** naive FAR > certified FAR, and agent pass rates are inflated on naive tasks.
- **Reporting:** raw counts with confidence intervals (Wilson). Every number is reported, including any that contradict the hypothesis.
- **Threats to validity:**
  - The near-misses come from the same model family as the tests (correlated blind spots). We mitigate this by generating near-misses with a different model from the test author.
  - The sample size is small. We state it.

## 5. Benchmark plan (impact)

- **Agents (U-3 dependent):**
  - Config A: `claude-code` + `claude-sonnet-5-5`.
  - Config B: `claude-code` + `claude-haiku-5-5`, or `mini-swe-agent` + Sonnet.
  - Config C (if budget allows): `claude-code` + `claude-opus-5-5`.
- **Protocol:**
  - `harbor run -p dataset/ -a <agent> -m <model> -k 2 -n 4`;
  - same timeouts for all configs;
  - agent network restricted, with the model host auto-allowed by Harbor **[VF]** (exact `network_mode` to be confirmed in the spike **[UA]**);
  - web search disabled automatically under restricted networking **[VF]**.
- **Outputs:**
  - pass@1 overall and by archetype;
  - difficulty tiers (the tasks no config solved are cross-checked against G8, so a task that is *hard* is distinguished from one that is *broken*);
  - `harbor analyze` flags for reward hacking and spec issues;
  - cost per trial.
- **Success criterion for "impact":** the dataset separates the configs (a non-trivial spread of pass rates), and per-archetype profiles differ. If no separation is observed, we report that honestly and analyse why.
- **Contamination note:** tasks are new features, so they cannot be in any training data. The base repo may be public, and we state that.

## 6. Generalisation evidence (criterion 1)
1. **Supplied repo:** at least 15 certified tasks across at least 6 archetypes.
2. **Second repo** (the stand-in used during development, a different domain and ideally a different language): at least 5 certified tasks with **no code changes**, only configuration.
3. Report pass and reject rates per stage for both repos.

## 7. Evidence inventory for judges (what goes into `evidence/`)
- `dataset/` (Harbor tasks) plus `harbor view`-ready `jobs/`
- Per task: `certificate.json`, `kill_matrix.csv`, `traceability.md`
- `rejected/` with reasons, and `funnel.md` (seeds → contracts → reconciled → certified, with drop reasons)
- `calibration/REPORT.md` (negative controls)
- `experiments/naive_vs_certified.md`
- `bench/bench_summary.json` plus the `harbor analyze` outputs
- `variation/variation_report.json` plus heatmaps (PNG)
- `ledger.jsonl` and `COSTS.md` (total spend, by stage)
- `MANUAL_INTERVENTIONS.md` (every human edit, which the rules require; we aim for none in the final batch)
- `LIMITATIONS.md`
