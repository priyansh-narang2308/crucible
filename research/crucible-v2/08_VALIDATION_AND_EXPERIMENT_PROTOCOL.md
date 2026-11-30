# 08 — Validation and Experiment Protocol

**Rule:** every number in the final submission comes from a run whose job directory or ledger entry is in `evidence/`. Hypotheses are labelled as hypotheses. No result in this document has been obtained yet.

## 1. Three layers of validation

| Layer | Question | Evidence |
|---|---|---|
| L1 Pipeline correctness | Does Crucible's code do what it says? | pytest unit and integration suite; golden certificate tests; flow-policy leak tests |
| L2 Detector calibration | Do the stages catch known-bad tasks? | Negative-control matrix (§2) |
| L3 Comparative value | Is Crucible better than a fair simpler pipeline? | Baseline experiment (§3) plus a small agent benchmark (§4) |

## 2. Negative controls (calibration)

**Method.** Each control is a deliberately corrupted variant of a **real certified task from the supplied repo**, not of a fixture. Each is run through `crucible certify`. **Pass condition:** the named stage flags it. Report the full matrix, including any control the pipeline misses.

| # | Planted flaw | Expected catching stage | Detection rule |
|---|---|---|---|
| NC1 | A hidden test reduced to `assert True` | S1 (passes on base) and S2 (no attributed kills) | F2P-on-base check; requirement R → WEAK or REJECTED |
| NC2 | All tests for R_k deleted | S2 | R_k has no tagged test, so R_k is REJECTED (attribution) |
| NC3 | R_k's tests replaced by tests that only exercise R_j | S2 (misattributed) | R_k near-misses classed `misattributed` |
| NC4 | Reference patch breaks an existing test | S1 (P2P on ref) | p2p < 100% |
| NC5 | A hidden assertion on a value no contract example states | S0 trace check | Assertion without a contract reference is rejected |
| NC6 | Contract clause with an unstated boundary (`>` vs `≥` unspecified) | S0 alt-reading probe | AMBIGUOUS flagged |
| NC7 | `reference.patch` copied into the agent image | P (lint `agent-image-test-leak` + image scan) | packaging fail |
| NC8 | Time-dependent flaky hidden test | S1 (baseline ×3, oracle ×2) | outcome mismatch |
| NC9 | Verifier with `HARDEN=0` (naive) | P (template check) + tamper replay | The tamper patch is accepted by the naive verifier and rejected by the hardened one (as in `03` Spike 1, reproduced on a real task) |
| NC10 | A "near-miss" that is actually allowed by the contract | S2 validity check 3 / reviewer | marked `invalid` / `disagree` |

The result goes in `evidence/calibration/REPORT.md`, a table of flaw → stage → caught or missed.

**Honest outcome rule:** a missed control is reported, together with either a fix or a limitation note. It is never quietly removed.

## 3. Headline experiment: Baseline vs Crucible

### 3.1 Arms
- **Baseline (fair single-model pipeline).**
  - Same seed features and same repo.
  - Same model as Crucible's strongest role (Sonnet 5.5) and the same per-task budget cap.
  - One structured call produces instruction, reference patch and tests (with the repo context).
  - Then: oracle pass, nop fail, and P2P-on-ref, with one self-repair round on failure.
  - Packaged with the **same hardened Harbor verifier**, so the comparison isolates the generation method, not the sandboxing.
  - **This is a stronger baseline than "naive"**: it is what a competent team would ship.
- **Crucible.** The full Option B pipeline.

### 3.2 Units and sample size
- **Seeds:** N = 12 feature seeds on the supplied repo. The seed list is fixed and hashed **before** either arm runs.
- **Repeats:** each arm runs each seed **3 times** (different sampling seeds), giving 36 generated tasks per arm, or fewer if a generation fails. Failures count against yield.
- The budget may force N = 8. Whatever N is used is stated, and N is never changed after results are seen.

### 3.3 The judging set (shared, independent of both arms)

The judging set is the critical part for fairness. For each seed we build a **wrong-implementation set W_seed** from neither arm's tests:
- **W-proc:** procedural mutants of *each arm's own reference*, using an operator set disjoint from Crucible's discovery operators. The set is symmetric, so neither arm is favoured.
- **W-llm:** for each requirement in the seed's *natural-language feature description*, a third configuration (Sonnet with the "judge" template and seed, not used by either arm) writes up to 3 near-miss implementations against each arm's reference.
- **W-agent (Tier 2, optional):** failed claude-code submissions on either arm's task.
- **Validity of W items:**
  - procedural mutants must apply and import;
  - LLM and agent items are labelled `wrong` only after they **fail the seed's human-written acceptance examples**. The team writes 3–6 example I/O pairs per seed *before* running the arms; they are hashed and stored in `experiment/acceptance/`;
  - items that pass all acceptance examples are labelled `unresolved` and excluded, with the count reported.

### 3.4 Metrics (per arm)

| Metric | Definition | Unit |
|---|---|---|
| **False acceptance rate (FAR)** | Share of valid W items (wrong per the acceptance examples) that the arm's packaged verifier accepts (reward = 1) | wrong-implementation |
| **Requirement blind rate** | Share of acceptance-example-defined requirements for which some valid W item targeting it is accepted | requirement |
| **Correct rejection rate** | Share of "alternative correct" implementations (written by the team for 3 seeds, satisfying all acceptance examples) that the arm's tests *reject* (over-specification) | implementation |
| **Base-pass tests** | Share of hidden tests that pass on the unmodified base | test |
| **Oracle stability** | Oracle rewards ×2 identical | task |
| **Yield** | Certified (or shipped) tasks / attempts | attempt |
| **Cost** | USD and tokens per shipped task (from the ledger) | task |
| **Wall time** | Per shipped task | task |

**Grading.** W items are graded through **Harbor replay** (`07` §4) on each arm's package, so the actual verifier decides.

### 3.5 Statistics
- **Primary comparison:** FAR, paired by seed. Report each arm's FAR with a **Wilson 95% CI** on pooled items, plus the per-seed paired difference with a **bootstrap CI over seeds** (10,000 resamples, seed recorded).
- Items within a seed are correlated, so **the effective sample size is the number of seeds**. We say so, and we avoid p-value claims at N ≤ 12.
- **Repeat variance:** report the across-repeat range for each metric. A large range is a finding in itself.
- **Pre-registration:** this protocol, the seed list hash and the acceptance-example hashes are committed (or timestamped in the ledger) before the first arm run.
- **Hypotheses** (not results):
  - H1: FAR(Crucible) < FAR(Baseline).
  - H2: Crucible's correct-rejection rate is not higher than Baseline's; that is, the contract examples do not cause over-specification.
  - H3: Crucible costs more per shipped task. We report by how much.
- **Reporting:** every metric for both arms, including the ones where Crucible loses.

### 3.6 Threats to validity

| Threat | Mitigation | Residual |
|---|---|---|
| The judging set is LLM-generated and may share blind spots with Crucible | Human-written acceptance examples define "wrong"; the judge uses a separate configuration; W-proc is procedural | Acceptance examples are few and written by us |
| Team bias in writing acceptance examples | Written before the arms run, hashed | Same people built Crucible |
| Small N | Report CIs, no significance claims | — |
| Baseline under-engineered | It has the hardened verifier and a self-repair round, and the prompt is published | Reviewers may still argue it is weak |
| Overfitting thresholds to the supplied repo | Thresholds are fixed before the experiment, from the fixture and a dry run on 2 seeds that are excluded from N | — |

## 4. Agent benchmark (Tier 2, advisory)

- **Configs:**
  - `claude-code` + Sonnet 5.5;
  - `claude-code` + Haiku 5.5;
  - Opus only if the budget allows.
  - `-k 2`, `-n 2`, same timeouts across configs.
- **Prerequisite:** one paid smoke test confirming that inference works under `[agent] network_mode="allowlist", allowed_hosts=[]` (`03` Spike 3 [UV]).
- **Outputs:**
  - pass@1 per config and per requirement kind;
  - per-requirement pass rates, from the `req_*` reward keys;
  - failures triaged with `harbor analyze --failing` (advisory, cost logged).
- **Interpretation rule:** a task that no configuration solves is reported as *hard or possibly flawed*. It is not certified as "hard" without a human look.

## 5. Generalisation evidence (criterion 1)
- The supplied repo is the primary target.
- One real third-party Python repository (permissive licence; chosen on 19–20 Nov after seeing the supplied repo, so the two differ in domain), with **no code changes**, only `crucible.toml`. At least 3 tasks.
- Report the funnel for both repos: seeds → valid contracts → S1 pass → S2 certified → S3 reported → shipped.

## 6. Reproducibility package
- `make reproduce-offline`: replays the recorded LLM responses from `.crucible/cache/` and rebuilds every certificate for the supplied repo. Needs Docker, no API key.
- `make reproduce-experiment`: recomputes every statistic in §3 from the stored job directories and ledger.
- Pinned: Harbor 0.26.0, the Python lockfile (`uv.lock`), base images by digest, `crucible.toml` seeds.
