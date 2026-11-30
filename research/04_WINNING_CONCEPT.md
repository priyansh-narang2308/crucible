# 04 — The Winning Concept: CRUCIBLE

> **Crucible: a certified feature-task factory for Harbor.**
> *Every task ships with proof: proof it can be solved, proof the tests catch wrong code, and proof that it differs from the others.*

---

## 1. Problem

AI coding benchmarks are only as trustworthy as their tests. The published evidence shows tests are the weak point:
- SWE-bench Verified still had **5.2%** of instances with insufficient tests after review by 93 professional developers. Augmented tests overturned **92 "passing" patches** (UTBoost, ACL 2025). **[VF]**
- Terminal-Bench reviews every task by hand, at about **3 hours per task**, and later audits still found problems. **[VF / partly unverified]**
- 100% coverage can coexist with a **4% mutation score**: tests can execute code without checking it (MutGen). **[VF]**
- Harbor's own team says that `harbor lint` "does not guarantee task or verifier correctness". `harbor check` and `harbor analyze` are LLM judges. **[VF]**

Creating feature tasks *automatically* makes this worse. When one LLM writes the requirements, the solution and the tests, the tests tend to encode the solution's accidental behaviour, miss whole requirements, and pass plausible-but-wrong implementations. A benchmark built that way **over-rewards agents**, and the error is silent.

## 2. Core thesis

**An LLM may *propose* a task; only execution may *certify* it.** Crucible treats every generated task as a hypothesis. Each task must survive a gauntlet of executable falsification tests before it is packaged:
- run the task with **no** implementation;
- run it with **stub** and **happy-path-only** implementations;
- run it with **hundreds of mutated** implementations;
- run it with **requirement-targeted near-miss** implementations;
- run it with **sabotaged existing code**;
- run it with an **independently written** implementation.

Tasks that fail any gate are rejected or repaired, and the reason is logged. The survivors ship as standard Harbor tasks with a machine-readable **validity certificate**.

## 3. Target user and application
- **Primary user:** a benchmark or RL-environment builder, such as an AI lab, an eval vendor like Innodata, or an internal platform team. They need many realistic, trustworthy coding tasks on *their own* codebases.
- **Application:** evaluating and training AI coding agents on feature development, the area where agents are weakest. FeatureBench reports 11% for the best model on large features. **[VF]**
- **Why errors matter:** a task whose tests accept wrong code inflates leaderboard scores and sends a corrupted reward signal into RL training. The model learns to write wrong code that passes.

## 4. Primary workflow (CLI)
```
crucible ingest   <repo> --commit <sha>      # build base image, baseline suite ×3, coverage map, symbol index
crucible plan     --n 30                     # archetype × integration-point seeds, deduped by signature
crucible forge    --seed <id> | --all        # contract → blind reference ∥ blind tests → reconcile
crucible certify  <task> | --all             # gauntlet G0–G9 → certificate.json + kill matrix
crucible package  --out dataset/             # Harbor tasks + dataset.toml (+ .harborignore'd evidence)
crucible variation dataset/                  # footprint signatures, distinctness matrices, coverage of archetypes
crucible bench    dataset/ -a claude-code -m <model> ...   # wraps `harbor run`; calibrates difficulty
crucible report   dataset/                   # human-readable evidence report (HTML/MD) for judges
crucible demo                                 # the scripted 5-minute live demo (cached-safe)
```

## 5. How it works

### Stage 0: RepoIntel (understand the repo deterministically)
- Pin the starting commit, and record the tree hash and the base Docker image digest.
- **Strip future history:** the agent sees a single-commit repo. This prevents the "peek at later commits" leak that Harbor's rubric warns about.
- Detect the language, build and test commands (heuristics, confirmed by an LLM, then **verified by running them**).
- Run the full suite 3 times. The result is the passing set P0, a flaky set F (excluded from the regression oracle) and the runtime.
- Build a **test→code coverage map** and a **symbol index** (tree-sitter) of modules, public APIs, entities, state and existing rules.

### Stage 1: Planner (meaningful variation by design)
- Seeds are drawn from an **archetype taxonomy** crossed with **integration points** that RepoIntel found:

| Archetype | Example on a shopping-cart repo |
|---|---|
| A1 Eligibility / rule logic | Discount codes with min-spend and category exclusions |
| A2 State machine / lifecycle | Order cancellation window with partial-refund states |
| A3 Aggregation / computation | Tiered shipping cost by weight bands |
| A4 Validation & error semantics | Address validation with structured error codes |
| A5 Permissions / access control | Staff-only price overrides with audit log |
| A6 Cross-component interaction | Loyalty points that react to refunds |
| A7 Precedence & conflict resolution | Stacking rules when multiple promotions apply |
| A8 Temporal rules | Time-boxed flash sales; expiry semantics |
| A9 Idempotency / ordering | Duplicate-submission protection |
| A10 Configuration / feature flags | Region-specific tax behaviour behind a flag |

- Each seed declares a **behavioural signature**: archetype, entities touched, state variables, number of rules, and the existing behaviours it interacts with.
- Near-duplicate seeds are rejected *before* any money is spent.

### Stage 2: Contract (the single source of truth)
A structured **Feature Contract** (YAML) contains:
- the public interface (exact names and signatures);
- atomic requirements **R1…Rn**, each with an observable outcome and explicit boundary semantics (inclusive or exclusive, rounding, ordering);
- error behaviour;
- **regression obligations** (existing behaviours that must not change);
- non-goals.

A deterministic *ambiguity lint* flags vague verbs ("handle appropriately"), unspecified boundaries and unobservable requirements. An LLM critic runs as a second pass.

### Stage 3: Dual-blind construction (breaking circularity)
- **Implementer:** sees the repo and the contract, **never the tests**. It runs as a coding agent inside the base container and produces the reference patch P_ref.
- **Test author:** sees the contract, the interface and the repo's test conventions, **never P_ref**. It writes feature tests, each tagged with the requirement IDs it covers.
- **Reconciler:** runs the tests against P_ref. When they disagree, an adjudicator cites the contract to decide who is wrong. If the *contract* is ambiguous, it is amended and both sides regenerate. After at most 2 rounds the task is discarded and the discard is logged as evidence.

### Stage 4: The certification gauntlet (executable evidence)

| Gate | Check | Pass condition |
|---|---|---|
| G0 Hygiene | `harbor lint --extend-select ALL`; schema; test identifiers ⊆ instruction ∪ repo symbols; no test or solution in the agent image | Clean |
| G1 Reproducible build | Base image builds from the pinned digest; baseline suite deterministic | 3/3 identical |
| G2 Solvable (Oracle) | `harbor run -a oracle` | Reward 1, 3/3 runs |
| G3 Non-vacuous (Nop) | `harbor run -a nop`, **plus a per-test check** | Reward 0, **and every** feature test fails on the base repo |
| G4 Regression-safe | P2P suite (P0 minus F) on P_ref | All pass |
| G5 **Requirement adequacy** | Kill matrix over (a) diff-targeted rule mutants of P_ref, (b) **one near-miss implementation per requirement**, (c) stub and happy-path-only implementations | Every requirement killed by ≥ 1 test; mutation score ≥ threshold after equivalent-mutant filtering |
| G6 Regression adequacy | **Sabotage** mutants injected into *existing* code in the feature's footprint, on top of P_ref | P2P (plus generated characterisation tests) catches ≥ threshold |
| G7 Spec ↔ test alignment | Deterministic traceability (each test → R-IDs; each R-ID → ≥ 1 test), plus advisory `harbor check` rubric | Full traceability; check findings logged |
| G8 Independent solvability | A *different* model or agent solves it from `instruction.md` alone through Harbor | Pass ⇒ "independently solvable". Fail ⇒ `harbor analyze` triage; a spec fault ⇒ repair or reject |
| G9 Leakage | Single-commit history, canary GUID, agent network policy, separate verifier, sanitised artifacts | All hold |

Gates that fail trigger **targeted repair** where possible:
- A surviving mutant gets a new killing test, validated on P_ref (MutGen-style).
- Weak regression protection gets **characterisation tests** generated from the *base repo's* observed behaviour. These are a human-independent oracle.

### Stage 5: Variation analytics (proving the variation is meaningful)
- **Family level:** behavioural-footprint signatures. These record which source files and functions the reference touches, which existing tests exercise that area, and the archetype and rule structure. We report pairwise Jaccard distances and coverage of the archetypes.
- **Variant level:** for tasks that share an interface (rule variants of one feature), a **cross-execution distinctness matrix**: run task A's tests against task B's reference. A reworded duplicate would pass the other's tests, so it is rejected automatically. *Variation is proven by execution, not asserted by wording.*

### Stage 6: Benchmark and calibration (impact)
- Run the certified dataset with 2 or more agent/model configurations through `harbor run`.
- Report pass rates by archetype and difficulty, triage failures with `harbor analyze`, and show the dataset **discriminates** between agents.

### Headline experiment: "What does certification buy?"
- Generate the same seeds with the **naive pipeline** (T1-G: one LLM writes everything; only oracle and nop checks).
- Run Crucible's near-miss and mutant gauntlet *against the naive tasks*.
- Report the **false-acceptance rate**: the fraction of naive tasks whose tests accept at least one requirement-violating implementation.
- Compare agent pass rates on naive versus certified versions of the same feature. This would show score inflation if it exists.
- **No numbers are claimed in advance. This is an experiment, not a promise.**

## 6. Precise technical innovation

1. **Requirement-level adequacy certificates:** a near-miss implementation per contract clause, plus diff-targeted mutation, producing a requirement × test kill matrix for *newly synthesised* feature tasks.
2. **Dual-blind construction** with contract-cited adjudication, which removes the circular "tests mirror the reference" failure.
3. **Regression adequacy as a measured quantity:** sabotage mutants of existing code in the feature's footprint. "Regression checks protect existing functionality" becomes a number instead of a claim.
4. **Execution-proven variation:** cross-execution distinctness matrices and footprint signatures.
5. **Native Harbor integration:** separate-verifier tasks, oracle and nop gates, `.harborignore`d evidence, `harbor lint`/`check`/`analyze` composed into one certification flow.

**Not novel, and stated honestly:** mutation testing, F2P/P2P testing, N-version programming, characterisation tests, LLM test generation. Our contribution is the **composition and its application to automated new-feature task synthesis**, with measured, per-task evidence.

## 7. Why it beats the obvious alternatives

| Alternative | Its weakness | Crucible's answer |
|---|---|---|
| LLM writes everything, run once | Tests accept wrong code; circular | Dual-blind construction plus kill matrix |
| Feature ablation (FeatureBench) | Not new features; contamination; limited variety | New features from a contract; ablation kept as a fallback mode |
| History mining (SWE-bench) | Needs history; contaminated | No history needed; the history is stripped on purpose |
| "Generate 1000 tasks" | Count over meaning (the rubric says "meaningful variation beats a high task count") | Fewer tasks, each with proof, and proven distinctness |

## 8. Why judges should be impressed
- **The evidence is visible, not asserted.** The demo shows a wrong implementation being rejected by the specific test linked to the specific requirement it violates.
- **It speaks the organisers' language:** Harbor-native, and directly addresses the reward-hacking and verifier-weakness issues Harbor's own team wrote about on 28 Oct 2026.
- **Rejections are published.** We show which tasks failed which gates and why. That is honest engineering, which criterion 4 rewards.
- **It is commercially real:** it is the QA layer an eval-data company would sell.

## 9. Mapping to the criteria (summary; details in 07 and 10)

| Criterion | Crucible evidence |
|---|---|
| Implementation 25% | `crucible` end-to-end on the supplied repo **and** a second repo; one-command reproduction; pinned versions |
| Validity 25% | G2/G3/G4 per task; per-requirement kill matrix; regression-adequacy score; flake reruns |
| Variation 20% | ≥ 6 archetypes; footprint distance matrix; cross-execution distinctness for rule variants |
| Originality 15% | Requirement-level certification; dual-blind; cost ledger; published rejection log and limitations |
| Impact 15% | Agent benchmark showing discrimination; naive-vs-certified false-acceptance experiment; clear live demo |

## 10. Explicit non-goals
- No web dashboard beyond a static HTML evidence report. `harbor view` covers trajectories.
- No training or fine-tuning of models.
- No claim that tasks are bug-free. We claim *measured* adequacy, within limits we state.
- No support for every language. First-class Python and JS/TS; others are best-effort through generic textual mutation.
- No large-scale generation (thousands of tasks). The target is 15–25 certified tasks with deep evidence.

## 11. Things we must avoid building
- A pretty UI that hides weak evidence.
- Any metric without a written definition (no arbitrary "quality score 87/100").
- Manually edited tasks presented as automatic. Any manual edit is logged in `MANUAL_INTERVENTIONS.md`.
- Ground truth decided by the agent being evaluated.
- Tests that check incidental output formats the instruction never specified.

## 12. The three biggest risks (full register in 09)
1. **The supplied repo is hostile:** slow, flaky or exotic-language tests. *Mitigation:* test slicing through the coverage map, feature-test-only mutation runs, generic textual mutators, and the ablation fallback mode.
2. **Scope creep across 10 gates.** *Mitigation:* strict P0/P1/P2 priorities (08). G0–G5 are P0. A vertical slice by 21 Nov.
3. **LLM implementer failure on a real repo.** *Mitigation:* use Claude Code itself (through Harbor) as the implementer, small feature scope (5–150 LoC), repair loops, and discards logged as evidence.

## 13. Confidence statement
We think this is the strongest *ceiling* available. Winning is not guaranteed. Our honest estimate is a 25–35% chance of first place if we deliver P0 and P1 on schedule, and much lower if we only deliver P0. The structure of the plan makes sure that even a P0-only delivery is a credible, valid Track 1 submission.
