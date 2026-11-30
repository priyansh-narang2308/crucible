# 11 — Implementation Roadmap (18 Nov → submission 5 Dec, deadline 6 Dec)

**Assumptions:**
- Team capacity: about 6 focused hours per day per person. Adjust if the team is larger.
- Local Mac with Docker Desktop (VM: 10 CPU, 7.75 GiB). No CUDA.
- API budget not yet set: **set it on 19 Nov** before any paid call.
- Harbor pinned to 0.26.0.

**Critical path:** packaging on the supplied repo → contract + tests → S2 attribution → holdout → experiment → demo.

| Day | Date | Work | Exit criterion (evidence) |
|---|---|---|---|
| D1 | Wed 18 Nov | V2 red-team done (this folder). Repo skeleton: `pyproject` (uv), `crucible` package, CI (`pytest`, `ruff`), pinned Harbor | `make test` green on the empty skeleton |
| D2 | Thu 19 Nov | **Explainer: get the supplied repo.** Run `crucible ingest` (profile, baseline ×3, coverage). Set the API budget. Send the U-1/U-2 questions if they are still open. Check the scope trigger | `repo_profile.json`, `baseline.json`; go/no-go on language |
| D3 | Fri 20 Nov | `crucible.harbor` package writer from the spike templates, generalised: `export_patch.sh`, hardened `test.sh`, `run_hidden.py`. **Spike: non-root `[agent] user`**, and the replay check on the supplied-repo images. Choose the second repo | One **hand-written** feature task for the supplied repo passes oracle ×2 = 1, nop = 0, lint clean |
| D4 | Sat 21 Nov | `crucible.contract`: schema, validator, instruction renderer, example harness. `crucible.ledger` + `crucible.llm` (record/replay, budget) | Validator unit tests; the hand task's contract validates |
| D5 | Sun 22 Nov | `crucible.gen`: seed → contract author → probe → reviewer → reference → tests (flow policy enforced + tests). **Scope check (22 Nov)** | First fully generated task passes S1 on the supplied repo |
| D6 | Mon 23 Nov | `crucible.sandbox` warm loop; `lang.python` mutators (discovery operators) and stubs; JUnit parse | Mutant loop runs ≥ 50 mutants per task in < 10 min |
| D7 | Tue 24 Nov | S2: near-miss generation, validity checks 1–4, attribution, statuses, repair loop | Kill matrix + statuses for 3 tasks |
| D8 | Wed 25 Nov | S3: holdout generator (disjoint operators + sealed LLM), freeze, scoring, denominators; regression provenance. **Scope check (25 Nov)** | `certificate.json` complete for 3 tasks |
| D9 | Thu 26 Nov | `crucible.report` (certificate → REPORT.md, funnel). Batch generation run #1 on the supplied repo (seeds 1–12) | ≥ 5 shipped |
| D10 | Fri 27 Nov | Fix pipeline failures from run #1. Negative controls NC1–NC9 | Calibration report |
| D11 | Sat 28 Nov | **Tier 1 freeze.** Run #2 → ≥ 8 shipped tasks. `make reproduce-offline` works | Tier 1 exit |
| D12 | Sun 29 Nov | Baseline arm implementation; acceptance examples written and hashed (before any arm run); protocol pre-registered | Baseline yields packages on 2 dry-run seeds |
| D13 | Mon 30 Nov | Experiment runs (both arms × 3 repeats); W-set construction; replay grading | Raw results stored |
| D14 | Tue 1 Dec | Statistics (`crucible experiment report`); claude-code smoke test + small benchmark if the budget allows; second repo ≥ 3 tasks | Experiment report |
| D15 | Wed 2 Dec | Profile/variation report; compatible cross-execution; sabotage sensitivity. **Tier 2 freeze** | Tier 2 exit |
| D16 | Thu 3 Dec | README, LIMITATIONS, MANUAL_INTERVENTIONS, COSTS; slides (a **copy** of the template, never the original) | Docs complete |
| D17 | Fri 4 Dec | Demo rehearsal ×3; recorded fallback video; clean-clone reproduction test on a second machine or user | Reproduction log |
| D18 | Sat 5 Dec | **Submit** (morning IST). Buffer for portal issues | Submission receipt |
| — | Sun 6 Dec | Deadline (hold, no work planned) | — |

**Parallelisation** (if there are 2 or more people):
- Person A: harbor/sandbox/certify (D3, D6–D8).
- Person B: contract/gen/llm (D4–D5, D7 near-miss generation).
- Both: experiment (D12–D14).

**Weekly cost checkpoints:** compare ledger spend against the budget on 22 Nov, 26 Nov and 30 Nov. If spend is above 60% of budget by 26 Nov, move all generation roles except the contract author to Haiku and Batch.
