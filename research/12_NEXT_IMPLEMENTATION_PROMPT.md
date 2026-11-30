# 12 — Next Implementation Prompt (for Claude Code)

> Use this prompt **after** the 19 Nov explainer, once the supplied repository and the interface specification are available. Fill in the bracketed fields first.

---

# MISSION: Build CRUCIBLE, a certified feature-task factory (Innodata AI Hackathon, Track 1)

You are the principal engineer implementing **Crucible**. The design is fixed and documented in `research/`. Read these files first, in this order: `00_EXECUTIVE_STRATEGY.md`, `04_WINNING_CONCEPT.md`, `06_SYSTEM_ARCHITECTURE.md`, `07_VALIDATION_AND_BENCHMARK_PLAN.md`, `08_EXECUTION_ROADMAP.md`. Do not re-litigate the track or concept choice unless you find one of the switch triggers S1–S3 in `02_TRACK_COMPARISON.md` §5. If you find one, stop and report it.

## Verified inputs (fill in before starting)
- Supplied repository: `[path or URL]` at commit `[sha]`; language `[ ]`; test command `[ ]`.
- Interface specification: `[path]`; Harbor version `[0.26.0 or organiser-pinned]`; required fields and restrictions: `[ ]`.
- Target models and usage limits: `[ ]`. Build-phase budget cap: `US$[ ]`.
- Stand-in second repository: `[name/path]` (selected 18 Nov).

## Step 0: Reconcile the spec (do this before writing code)
1. Diff the organiser interface spec against the Harbor assumptions in `05_TECHNICAL_RESEARCH.md` Part A and `06` §D4.
2. Write `research/13_INTERFACE_DELTA.md` listing every difference and how the packager will handle it.
3. Update the uncertainty register in `01` (U-1…U-10) with resolved facts and their sources.

## Step 1: Walking skeleton (target: one task end to end)
- `git init`.
- `uv` project with Python 3.12, Typer, Pydantic v2, `docker`, `anthropic`, `tree-sitter`, `jinja2`, pytest.
- Pin Harbor to the organiser version.
- Implement, in this order, keeping every stage idempotent and file-based (schemas from `06` §D):
  1. `crucible ingest`: base image (pinned digest, single-commit history), baseline ×3, flaky set, coverage map, symbol index.
  2. The LLM gateway, with a content-addressed cache, per-stage budget caps, and the `ledger.jsonl` row format.
  3. `crucible forge` for ONE seed: contract → implementer (Claude Code in the base container, which sees the contract only) ∥ test author (sees the contract only) → reconciler (≤ 2 rounds).
  4. `crucible package` → a Harbor task with a separate verifier. **First spike** the agent-diff-artifact flow and record the result in `13_INTERFACE_DELTA.md`.
  5. Gates G0–G4 using `harbor lint`, `harbor run -a oracle` (×3), `harbor run -a nop`, per-test F2P on base, and P2P on P_ref.
- **Exit criterion:** one task on the stand-in repo and one on the supplied repo, each with `certificate.json` showing G0–G4 PASS. Commit these as evidence.

## Step 2: Adequacy (G5)
- A diff-targeted textual mutator: operators for relational flip, boundary ±1, boolean negation, constant replace, return replace, statement deletion and condition removal, applied to **added hunks only**, with a fixed sampler seed.
- One near-miss implementation per requirement, generated with a **different model** from the test author, then probe-validated as behaviourally different from P_ref.
- Stubs: interface-only and happy-path-only.
- A probe-based equivalent-mutant filter; `kill_matrix.csv`; RKR and MS; a surviving-mutant repair loop (new test must pass on P_ref and fail on the mutant).
- The calibration negative controls from `07` §3.2 → `calibration/REPORT.md`.

## Step 3: P1 items (in this order)
G6 sabotage plus characterisation tests → G7 traceability plus `harbor check` → variation analytics → G8 independent solvability → benchmark with 2 configs → naive-vs-certified experiment → second-repo run → report generator.

## Non-negotiable rules
- **Never fabricate results.** Every number in any document must trace to a file under `evidence/` or `ledger.jsonl`.
- The evaluated agent never produces ground truth. The test author never sees P_ref, and the implementer never sees the tests. Enforce this in code and log it.
- Every manual edit goes in `MANUAL_INTERVENTIONS.md`.
- No secrets in git: use `.env.example`, and run `gitleaks` before every push.
- Don't add P2 features until P1 is complete (the P2 go/no-go decision is on 1 Dec).
- Keep Docker disk usage under 15 GB, and log the API spend daily against the cap.
- Write pytest tests for Crucible itself as you go, including a toy-repo end-to-end run in **replay mode** (no API key needed), under 5 minutes.

## Definition of done for the submission (5 Dec)
- `make verify` passes from a fresh clone.
- ≥ 15 certified tasks on the supplied repo across ≥ 6 archetypes, and ≥ 5 on the second repo.
- The `evidence/` inventory from `07` §7 is complete.
- README with setup, run, reproduce and "how to verify our claims".
- `LIMITATIONS.md`, `COSTS.md`, and a reuse disclosure (Harbor, tree-sitter, and so on).
- Demo script rehearsed; backup video recorded; deck rebuilt from `Template.pptx` for Track 1 only.

Start with Step 0. Report progress against the plan at the end of each step.
