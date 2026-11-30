# 09 — Competitive Rubric Mapping

The rubric text is verbatim from `research/01` §5 (event page read on 17 Nov 2026).

## 1. Criterion-by-criterion

| # | Criterion (weight) | What judges look for (rubric words) | Crucible V2 evidence | Where | What a typical competitor shows [EI] |
|---|---|---|---|---|---|
| 1 | Working implementation and repeatability (25%) | "runs end to end on the supplied repository and generalises beyond one hand-prepared example" | `crucible generate --repo <supplied>` produces ≥ 8 shipped tasks. A second real repo with no code change. `make reproduce-offline` without an API key. Pinned Harbor 0.26.0 | `08` §5–6 | A script that works on the supplied repo, maybe with hand fixes |
| 2 | Validity and validation evidence (25%) | "Tasks are solvable; reference implementations pass; feature tests detect missing or wrong behaviour; regression checks protect existing functionality" | **Solvable/pass:** S1 oracle ×2 and nop in Harbor (job dirs). **Detect wrong behaviour:** per-requirement attributed near-miss kills (S2) and a **sealed holdout** score (S3) with full denominators. **Regression:** existing-test and documented obligations, reported by provenance. **Detector calibration:** 10 negative controls. **Verifier integrity:** the tamper matrix | `05`, `08` §2, `03` | Oracle passes plus "tests pass". Perhaps a mutation score on the same mutants used to write the tests |
| 3 | Meaningful variation (20%) | "differ in behaviour, rules or interactions, not just wording or names" | A behavioural profile per task from a closed requirement-kind taxonomy, with taxonomy coverage across the dataset and interacting-rule counts. Cross-execution on compatible pairs only | `05` §F | Many tasks, or diversity counted by text embeddings |
| 4 | Original approach and engineering judgement (15%) | "Design choices, sensible scope, responsible use of resources and honest statement of limitations" | The red-team audit (`01`). Prior-work positioning against SWE-ABS (`04`). Cost ledger and budget caps. Warm-container mutation instead of per-mutant trials. "Unresolved, never equivalent". `LIMITATIONS.md` | `01`, `04`, `07` §5 | Unbounded LLM loops; novelty claims |
| 5 | Practical impact and communication (15%) | "Value for evaluating AI coding systems; clarity of the demo" | Headline: "on held-out wrong implementations, the baseline pipeline's tests accepted X% vs Crucible's Y%" (once measured). Agent benchmark with per-requirement pass rates. A 6-minute demo, one task end to end | `08` §3–4, `10` §4 | Leaderboard of agents on their tasks |

## 2. Brief "How to stand out" checklist

| Brief line | Answered by |
|---|---|
| "Prove each implementation meets its requirements" | S1 oracle ×2, plus the per-requirement positive witnesses executed against the contract examples |
| "Show tests catch missing or incorrect behaviour" | Stubs (missing behaviour), attributed near-misses (incorrect behaviour per requirement), holdout adequacy |
| "Vary behaviour, rules or interactions, not just names" | Profile taxonomy coverage; interaction requirements as a required kind in ≥ 30% of tasks |
| "Meaningful variation beats a high task count" | 10–20 tasks, each with deep evidence; the funnel shows rejected tasks |
| "Packages tagged to their starting repo version" | `[metadata].base_commit` + `contract_sha256` in `task.toml` |
| "A live demo generating and validating a package" | Live: `crucible generate --seed <one>` with a recorded fallback (`--replay`) in case of network or API trouble |

## 3. Where we could lose points, and the counter

| Risk | Counter |
|---|---|
| "Too few tasks" | Rubric line: "Meaningful variation beats a high task count". Show the profile coverage |
| "Mutation testing isn't new" | Pre-empt it: cite SWE-ABS, and say what differs (`04` §3) |
| "LLM checks LLM" | The human-written acceptance examples, the human review sample and the procedural holdout are outside the LLM loop. Say so plainly |
| "Demo too technical" | One picture: a requirement, its wrong twin, the test that caught it, and the holdout number. See `10` §4 |
| "Does it work on the supplied repo?" | The first demo minute is on the supplied repo, and the job directories are shipped |
| "Results look cherry-picked" | Pre-registered protocol, full funnel, every metric reported including losses |
