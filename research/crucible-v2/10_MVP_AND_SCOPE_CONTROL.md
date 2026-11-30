# 10 — MVP and Scope Control

## 1. Tiers

Each tier must **work on the real supplied repo**. Any fixture (such as the `03` spike repo) is labelled `fixture` in its path, and never appears in submission numbers.

### Tier 1: the minimum credible submission (target: 28 Nov)
- `crucible ingest` → repo profile, baseline ×3, coverage map, unsupported exits.
- `crucible generate`:
  - seeds;
  - contract (author + deterministic validator + alt-reading probe + reviewer);
  - reference;
  - tagged hidden tests;
  - instruction rendered from the contract.
- `crucible certify`:
  - S1 (Harbor oracle ×2, nop, F2P on base, P2P on ref);
  - S2 (stubs + discovery near-misses + procedural mutants, attribution, ≤ 2 repair rounds);
  - test freeze;
  - S3 holdout (procedural disjoint operators + sealed LLM set) with full denominators;
  - regression by provenance (existing-test and documented; observed-only advisory).
- `crucible package`: hardened Harbor template, lint-clean, leak scan, `certificate.json` + `REPORT.md`.
- Ledger, budget caps, record/replay cache, `HARBOR_TELEMETRY=off`.
- **≥ 8 shipped tasks on the supplied repo**, ≥ 4 requirement kinds, ≥ 3 tasks with interaction requirements.
- Negative controls NC1–NC9 on real tasks.
- **The Tier 1 alone is a strong submission** for criteria 1, 2 and 4.

### Tier 2: the differentiators (target: 2 Dec)
- Baseline vs Crucible experiment (`08` §3), possibly with reduced N.
- Harbor replay-grading agreement check (3 per task).
- Agent benchmark with 1–2 configurations (after the smoke test).
- Behavioural-profile dataset report and compatible cross-execution.
- Regression sabotage sensitivity per provenance.
- A second real repo, ≥ 3 tasks.

### Tier 3: only if everything above is done (target: 4 Dec, else drop)
- `crucible audit` on 3–5 FeatureBench-Lite tasks through the Harbor adapter.
- Hypothesis property tests from contract invariants.
- `harbor check` with a custom contract rubric on a sample.
- A second language adapter.

## 2. Explicit cut list (do NOT build)

| Item | Why cut |
|---|---|
| Web dashboard | `REPORT.md` + `harbor view` are enough for the demo |
| Dual-blind as a correctness claim | Refuted (`01` Q2). The information-flow policy stays |
| Equivalence-by-probe | Renamed `unresolved`; no claim |
| Mutation runs through Harbor trials (one per mutant) | About 35 s overhead each. Warm loop plus replay sampling instead |
| G8 agent solvability as a gate | Cannot separate "hard" from "broken"; costly |
| Multi-step tasks, compose environments, MCP servers in tasks | Out of scope and confound difficulty |
| Registry publishing, `metric.py` | Not needed; `metric.py` is ignored locally anyway |
| A "quality score" | No defensible weights |
| Two languages first-class in Tier 1 | Time |
| Fine-tuning or local models | No CUDA, no time |

## 3. Scope triggers (decide on dates, not feelings)

| Date | Check | If it fails |
|---|---|---|
| 19 Nov (explainer) | Supplied repo is Python and the test suite runs in < 5 min | Non-Python: swap the Tier 1 LanguageAdapter to that language and drop the second repo. Suite > 5 min: test slicing by coverage map |
| 22 Nov | One task packaged end to end by hand-assisted pipeline, Harbor oracle = 1, nop = 0 on the supplied repo | Stop all Tier 2 planning; pair on packaging |
| 25 Nov | S2 attribution working on ≥ 3 tasks | Drop the LLM holdout; keep the procedural holdout only |
| 28 Nov | ≥ 8 shipped tasks | Ship what exists; Tier 2 limited to the experiment at N = 6 |
| 2 Dec | Experiment complete | Report partial N honestly; no agent benchmark |
| 4 Dec | Freeze | Only docs, demo and video after this |

## 4. The smallest impressive demo (6 minutes)

1. **(0:00–0:40) The problem, one slide.** "Generated tasks often have tests that accept wrong code." Show the naive-verifier tamper case from `03`: wrong code, reward 1.
2. **(0:40–2:30) Live: one feature on the supplied repo.**
   - Run `crucible generate --seed discount-rules`.
   - Show the contract with a **boundary example**.
   - Show the alt-reading probe catching an ambiguity, and the example it added.
3. **(2:30–4:00) The wrong twin.** Run `crucible certify`. Show R2's near-miss (`>` instead of `≥`) and the one test that fails for R2 *and only R2*. Then show the sealed holdout result: "killed 41 of 49 valid, 6 unresolved, shown". (These numbers are placeholders until measured.)
4. **(4:00–5:00) Harbor.** `harbor run -a oracle` → 1, `-a nop` → 0. Regrade a holdout mutant → 0. Open the package and `certificate.json`.
5. **(5:00–6:00) The experiment.** One chart: FAR for Baseline vs Crucible, with CIs and N. Then the limitations slide.

**Fallback:** every live step has a recorded run (`--replay`), and a screen recording is prepared on 4 Dec.
