# 06 — System Architecture: Crucible

## A. Product definition

| Item | Definition |
|---|---|
| Name | **Crucible**: a certified feature-task factory for Harbor |
| Problem | Automatically generated coding tasks have tests that accept wrong code and specifications that are ambiguous, and nothing measures either |
| Core thesis | LLMs propose; execution certifies. A task ships only with executable evidence of solvability, adequacy, regression protection and distinctness |
| Target user | Builders of coding benchmarks and RL environments (labs, eval vendors such as Innodata) |
| Primary workflow | `ingest → plan → forge → certify → package → variation → bench → report` |
| Key differentiator | Requirement-level kill matrix plus measured regression adequacy plus execution-proven variation |
| Non-goals | Web dashboard, model training, thousands of tasks, every language as first-class |

## B. Architecture

```mermaid
flowchart TB
  subgraph IN["Inputs"]
    R["Supplied repo @ commit SHA"]
    IS["Organiser interface spec<br/>(Harbor version, rules)"]
    CFG["crucible.toml<br/>(budgets, models, thresholds, seeds)"]
  end

  subgraph S0["Stage 0 · RepoIntel (deterministic)"]
    B0["Base image builder<br/>(pinned digest, single-commit history)"]
    T0["Baseline runner ×3<br/>→ P0 passing set, F flaky set"]
    C0["Coverage map<br/>test → files/functions"]
    X0["Symbol index<br/>(tree-sitter)"]
  end

  subgraph S1["Stage 1 · Planner"]
    P1["Archetype × integration-point<br/>seed generator (LLM)"]
    D1["Signature dedupe<br/>(deterministic)"]
  end

  subgraph S2["Stage 2 · Contract"]
    K2["Feature Contract YAML<br/>R1..Rn, interface, obligations"]
    L2["Ambiguity lint (rules)<br/>+ LLM critic"]
  end

  subgraph S3["Stage 3 · Dual-blind construction"]
    I3["Implementer agent<br/>(sees contract, not tests)"]
    W3["Test author<br/>(sees contract, not P_ref)"]
    A3["Reconciler / adjudicator<br/>(cites contract)"]
  end

  subgraph S4["Stage 4 · Certification gauntlet (Docker)"]
    G0["G0 lint/hygiene"] --> G1["G1 reproducible build"] --> G2["G2 Oracle = 1"] --> G3["G3 Nop = 0 + per-test F2P"] --> G4["G4 P2P regression"]
    G4 --> G5["G5 kill matrix:<br/>mutants + near-misses + stubs"]
    G5 --> G6["G6 sabotage → regression adequacy"]
    G6 --> G7["G7 traceability + harbor check"]
    G7 --> G8["G8 independent solvability<br/>(other model via Harbor)"]
    G8 --> G9["G9 leakage"]
    RP["Repair loops:<br/>kill-surviving-mutant tests,<br/>characterisation tests"]
    G5 -. surviving mutants .-> RP
    G6 -. weak protection .-> RP
    RP -. re-verify .-> G2
  end

  subgraph S5["Stage 5 · Variation analytics"]
    V1["Footprint signatures<br/>+ distance matrix"]
    V2["Cross-execution<br/>distinctness matrix"]
  end

  subgraph S6["Stage 6 · Benchmark"]
    H["harbor run × agents/models"]
    AN["harbor analyze triage"]
  end

  subgraph OUT["Outputs"]
    DS["Harbor dataset/<br/>task dirs + dataset.toml"]
    CERT["certificate.json + kill_matrix.csv<br/>(.harborignore'd)"]
    REJ["rejected/ with reasons"]
    REP["Evidence report (HTML/MD)"]
    LED["Cost & provenance ledger"]
  end

  R --> B0 --> T0 --> C0
  B0 --> X0
  IS --> G0
  CFG --> P1
  X0 --> P1 --> D1 --> K2 --> L2 --> I3 & W3
  I3 --> A3
  W3 --> A3
  A3 --> G0
  C0 --> G4
  C0 --> G6
  G9 --> DS & CERT
  G0 & G2 & G3 & G4 & G5 --> REJ
  DS --> V1 & V2 --> REP
  DS --> H --> AN --> REP
  CERT --> REP
  LLM[("LLM gateway<br/>cache + budget + ledger")] --- P1 & K2 & L2 & I3 & W3 & A3 & G5 & RP
  LLM --> LED
```

## C. Component responsibilities

| Component | Inputs | Outputs | Notes |
|---|---|---|---|
| **LLM Gateway** | prompt templates, model routing | responses, ledger rows | Content-addressed cache (sha256 of model + prompt + params) → replays are deterministic. Per-stage budget caps. Retries with backoff. Every call is logged (tokens, $, latency, purpose, task_id) |
| **Sandbox Runner** | image, patch set, test selection | structured test results (JUnit/CTRF) | Thin wrapper over the Docker SDK for fast inner loops (mutants). **Harbor is used for the canonical gates G2, G3 and G8** so that the evidence matches the official interface |
| **RepoIntel** | repo path, SHA | `repo_profile.json`, base image, coverage map, symbol index | The test command is *verified by execution* |
| **Planner** | profile, archetype catalogue, N | `seeds.jsonl` | Rejects seeds with signature similarity > τ_seed |
| **Contract Builder** | seed, profile | `contract.yaml` | Ambiguity lint rules are deterministic and unit-tested |
| **Implementer** | contract, base image | `reference.patch` | Claude Code headless in the base container (or the Harbor claude-code agent against a draft task) |
| **Test Author** | contract, test conventions | `tests/feature/*` with R-ID tags | Never receives `reference.patch` (enforced by the orchestrator; audit-logged) |
| **Reconciler** | contract, failing tests, P_ref behaviour | verdict + amendments | At most 2 rounds |
| **Mutator** | `reference.patch`, language | mutant patches | Textual operators on *added* hunks; native tools optional |
| **Near-miss Generator** | contract, R_i, P_ref | `near_miss_Ri.patch` | Equivalence filter via differential probes |
| **Sabotager** | footprint files (base code) | sabotage patches | Applied on top of P_ref |
| **Certifier** | everything above | `certificate.json`, `kill_matrix.csv`, verdict | Pure function of recorded evidence; re-computable offline |
| **Packager** | certified task | Harbor task dir | Emits `task.toml` with provenance, `.harborignore`, separate verifier |
| **Variation Analyzer** | dataset | `variation_report.json` | Footprints, distances, distinctness matrices |
| **Bench** | dataset, agent matrix | Harbor jobs, `bench_summary.json` | Budget-capped; calls `harbor analyze` on failures |
| **Reporter** | all JSON | `report/index.html`, `REPORT.md` | Static; no server |

## D. Data and artifact specifications (v0 schemas; Pydantic models in implementation)

### D1. `repo_profile.json`
```json
{
  "repo": {"name": "supplied-app", "source": "<url-or-path>", "base_commit": "<40-hex sha>", "tree_hash": "<sha>"},
  "image": {"tag": "crucible/base:<sha12>", "digest": "sha256:..."},
  "language": "python", "framework": "flask", "package_manager": "uv",
  "commands": {"install": "...", "test": "pytest -q", "test_single": "pytest -q {nodeid}", "coverage": "..."},
  "baseline": {"runs": 3, "passing": ["tests/test_cart.py::test_add", "..."], "flaky": [], "duration_s": 41.2},
  "coverage_map_path": "coverage_map.json",
  "symbols_path": "symbols.json",
  "tool_versions": {"harbor": "0.26.0", "docker": "29.9.3", "python": "3.12.x"}
}
```

### D2. `seed.json`
```json
{"seed_id": "S07", "archetype": "A7_precedence", "integration_points": ["cart/pricing.py:apply_discounts"],
 "title": "Promotion stacking rules", "summary": "...",
 "signature": {"entities": ["Cart","Promotion"], "state_vars": ["applied_promotions"], "n_rules": 4,
               "interacts_with": ["existing:discount_codes"]},
 "est_loc": [40, 120]}
```

### D3. `contract.yaml` (the Feature Contract)
```yaml
contract_id: S07-v2
seed_id: S07
title: Promotion stacking rules
interface:
  - kind: function
    path: cart/pricing.py
    signature: "def apply_promotions(cart: Cart, promotions: list[Promotion]) -> PricingResult"
requirements:
  - id: R1
    text: "At most one promotion with stackable=false may apply; if several qualify, the one with the largest absolute discount wins."
    observable: "PricingResult.applied contains exactly one non-stackable promotion"
    boundaries: "Ties broken by lowest promotion.id"
  - id: R2
    text: "..."
errors:
  - id: E1
    when: "promotion.expires_at < cart.priced_at"
    behaviour: "promotion ignored; reason 'expired' recorded in PricingResult.skipped"
regression_obligations:
  - "Existing discount_codes behaviour unchanged when promotions == []"
non_goals: ["Currency conversion"]
amendments: [{round: 1, reason: "R1 tie-break unspecified", by: "reconciler"}]
```

### D4. Harbor task package (emitted)
```
tasks/s07-promotion-stacking/
├── instruction.md            # canary comment + contract rendered as prose + exact interface
├── task.toml                 # see below
├── environment/Dockerfile    # FROM crucible/base@sha256:… (single-commit repo, no tests/solution)
├── solution/solve.sh         # git apply /solution/reference.patch (+ alt solution via SOLUTION=2)
├── solution/reference.patch
├── tests/Dockerfile          # verifier image: base + test deps + baked /tests
├── tests/test.sh             # apply agent diff artifact onto pristine repo → run F2P + P2P → reward.json
├── tests/feature/…           # tagged feature tests
├── tests/p2p_selection.txt   # regression test ids
└── evidence/                 # listed in tests/.harborignore and solution/.harborignore → never uploaded
    ├── certificate.json
    ├── kill_matrix.csv
    ├── traceability.md
    └── logs/…
```
`task.toml` (illustrative; organiser spec overrides):
```toml
schema_version = "1.4"
source = "crucible@<git-sha> seed=S07 contract=S07-v2"
artifacts = ["/logs/artifacts/agent.diff"]

[task]
name = "crucible/s07-promotion-stacking"
description = "Implement promotion stacking rules in the cart pricing engine."
keywords = ["feature", "A7_precedence"]

[metadata]
base_repo = "supplied-app"
base_commit = "<sha>"
base_image_digest = "sha256:…"
archetype = "A7_precedence"
requirements = 5
crucible_certificate = "evidence/certificate.json"

[verifier]
environment_mode = "separate"
timeout_sec = 900

[agent]
timeout_sec = 3600

[environment]
network_mode = "allowlist"    # Harbor auto-allows the agent's inference host when the network is restricted [VF];
                              # exact mode (allowlist vs no-network) to confirm in the Day-2 spike [UA]
cpus = 2
memory_mb = 4096
```
**[UA] Spike needed (Day 2):** the best way to get the agent's working-tree changes to a separate verifier. Options are a post-agent `git diff` artifact versus a directory artifact. Harbor collects artifacts after the agent runs and copies them into the verifier at their source paths. **[VF]**

Reward (`reward.json`): `{"reward": 1|0, "f2p_pass_rate": float, "p2p_pass_rate": float}`. Binary `reward` = all F2P **and** all P2P pass, the same as SWE-bench/FeatureBench semantics.

### D5. `certificate.json`
```json
{
  "task_id": "s07-promotion-stacking", "crucible_version": "<git-sha>", "created_at": "2026-11-27T10:00:00Z",
  "provenance": {"base_commit": "...", "image_digest": "...", "contract_id": "S07-v2",
                 "llm_calls": 23, "llm_cost_usd": 2.41, "models": {"contract": "claude-opus-5-5", "...": "..."},
                 "manual_interventions": []},
  "gates": {
    "G0_hygiene":   {"pass": true, "harbor_lint": "evidence/lint.json"},
    "G1_build":     {"pass": true, "runs": 3},
    "G2_oracle":    {"pass": true, "rewards": [1,1,1], "harbor_job": "jobs/…"},
    "G3_nop":       {"pass": true, "reward": 0, "f2p_tests_failing_on_base": "14/14"},
    "G4_regression":{"pass": true, "p2p_passed": "212/212", "flaky_excluded": 1},
    "G5_adequacy":  {"pass": true, "requirements_killed": "5/5",
                     "mutants": {"generated": 61, "build_failed": 4, "equivalent_filtered": 6, "killed": 48, "survived": 3},
                     "mutation_score": 0.94, "near_miss": {"R1": "killed_by:[test_r1_tie_break]", "...": "..."},
                     "stubs": {"interface_only": "killed", "happy_path_only": "killed"}},
    "G6_regression_adequacy": {"pass": true, "sabotage": {"generated": 20, "killed": 17}, "score": 0.85,
                               "characterization_tests_added": 4},
    "G7_alignment": {"pass": true, "untraced_tests": 0, "untested_requirements": 0, "harbor_check": "evidence/check.json"},
    "G8_independent": {"status": "pass", "agent": "claude-code", "model": "claude-sonnet-5-5", "harbor_job": "jobs/…"},
    "G9_leakage":   {"pass": true, "history_commits": 1, "canary": "…"}
  },
  "verdict": "CERTIFIED",
  "limitations": ["Equivalent-mutant filter is probe-based (may misclassify)", "..."]
}
```

### D6. Other records
- **`ledger.jsonl`** (one row per LLM call): `{ts, task_id, stage, model, input_tokens, output_tokens, cache_read_tokens, usd, latency_ms, cache_hit, request_hash}`.
- **`rejected/<seed>.json`**: `{seed_id, stage, gate, reason, evidence_paths, cost_usd}`.
- **`variation_report.json`**: `{tasks:[…], archetype_histogram, footprint_jaccard_matrix, distinctness_matrices:{family:[[…]]}, duplicates_rejected:[…]}`.
- **`bench_summary.json`**: `{agents:[{name, model, n_trials, pass_at_1, by_archetype:{…}, cost_usd}], analyze:{hack_flags, spec_flags}}`.
- **Error/failure report:** every exception is captured with stage, task_id and a traceback hash. The pipeline is **resumable per task**, because stage outputs are idempotent files.

## E. Error handling, logging, reproducibility
- **Idempotent stages:** each stage writes `stage.done.json` holding the hash of its inputs. Re-running skips completed work unless the inputs changed.
- **Determinism:**
  - pinned image digests;
  - the `uv.lock` lockfile;
  - recorded Harbor version;
  - LLM response cache committed for the sample dataset, so judges can replay without API keys;
  - fixed seeds for the mutation sampler;
  - test reruns ×3 to quantify flakiness.
- **Failure isolation:** one task failing never stops the batch. It goes to `rejected/`.
- **Logging:** structured JSON logs per task, plus a rich console summary.
- **Secrets:** taken from the environment only. `.env.example` is committed. `gitleaks` runs in pre-submission checks.

## F. Technology selection

| Concern | Options considered | Choice | Why |
|---|---|---|---|
| Language | Python, TypeScript | **Python 3.12** | Harbor is Python ≥ 3.12 **[VF]**; richest testing and mutation ecosystem |
| Env / deps | pip, poetry, uv | **uv** (installed, 0.8.19) | Fast; lockfile; Harbor recommends `uv tool install` |
| CLI | argparse, Click, Typer | **Typer** | Typed and concise; Harbor itself uses Typer **[VF]** (`harbor.cli.main:app`) |
| Schemas | dataclasses, attrs, Pydantic v2 | **Pydantic v2** | Validation plus JSON schema export for the docs |
| Task interface | Harbor as library, Harbor CLI | **Harbor CLI via subprocess, pinned 0.26.0**, behind an adapter | The CLI is the stable public contract; the library internals have frequent breaking changes (see CHANGELOG) **[VF]** |
| Sandbox | Harbor-only, raw Docker SDK | **Both**: Docker SDK (`docker` py) for fast mutant loops; Harbor for canonical gates | Harbor's per-trial overhead is too heavy for hundreds of mutants; gate evidence should still be Harbor-native |
| Code analysis | regex, ctags, tree-sitter, LLM-only | **tree-sitter** (py-tree-sitter + language pack) with LLM summarisation | Multi-language; deterministic |
| Mutation | mutmut / cosmic-ray (Py), Stryker (JS), PIT (Java), custom | **Custom diff-targeted textual operators** plus optional native tools | Language-agnostic; mutates only the feature diff, so it is fast and relevant |
| Coverage | coverage.py, c8/istanbul | Per detected language | Footprint plus regression selection |
| LLM | Organiser API (Claude expected), others | **Anthropic Python SDK** via the gateway; models by stage (below) | Expected organiser provision; one cache namespace per model |
| Coding agent | Claude Code, mini-swe-agent, OpenHands | **Harbor `claude-code` agent** (implementer and G8), **mini-swe-agent** as a cheaper second bench agent | Built-in to Harbor **[VF]**; supports OAuth subscription tokens **[VF]** |
| Storage | SQLite, JSON files | **Files (JSON/YAML/JSONL)** | Inspectable by judges; git-diffable |
| Report | Streamlit, React, static | **Jinja2 → static HTML + Markdown** | No server; opens offline; plus `harbor view` |
| Tests of Crucible itself | pytest | **pytest** with golden fixtures, plus a tiny toy repo fixture | Our own validation evidence |

**Model routing (initial; tune by measurement):**
- Planner, Contract, Adjudicator: `claude-opus-5-5` (low volume, reasoning-heavy).
- Test author and near-miss generator: `claude-sonnet-5-5`; near-miss calls go through the Batch API where latency doesn't matter.
- Ambiguity critic and summaries: `claude-haiku-5-5`.
- Implementer: Claude Code with Sonnet 5.5 by default, escalating to Opus 5.5 on failure.
- G8 independent solver: a different config from the implementer (e.g. Opus vs Sonnet, or mini-swe-agent).

## G. Resource and cost plan [EI, using VF list prices from 05-E]

| Item | Assumption | Est. USD |
|---|---|---|
| Plan (30 seeds) | 2 Opus calls, ~40k in / 15k out | ≈ 0.5 |
| Per candidate task: contract + critic + tests + reconcile | ~60k in / 20k out mixed Opus/Sonnet | ≈ 0.4–0.8 |
| Per candidate: implementer agent | Claude Code, ~300k in (mostly cached) / 25k out, Sonnet | ≈ 0.5–1.5 |
| Per candidate: near-misses (≈ 5 req) + repair tests | Sonnet via Batch (−50%) | ≈ 0.2–0.4 |
| Per candidate: G8 independent solve | 1 agent run | ≈ 0.5–2.0 |
| **40 candidates → ~20 certified** | | **≈ 65–190** |
| Benchmark: 2 configs × 20 tasks × 2 attempts | 80 trials | ≈ 40–150 |
| Naive-vs-certified experiment | 20 naive tasks + gauntlet (compute only) | ≈ 10 |
| Development iteration overhead | prompts and debugging | ≈ 50–100 |
| **Total build-phase estimate** | | **≈ US$165–450** |

- If organiser limits are lower: cut G8 to a 30% sample, use Haiku for the critic and the near-miss *first drafts*, and run the benchmark with 1 attempt. That brings the floor to about $80.
- **Compute:**
  - one base image (≈1–3 GB) plus a verifier image per task (shared layers);
  - mutant runs: ~20–60 per task × feature-test runtime (seconds), run 4–6 at a time;
  - full-suite P2P runs only for P_ref and sabotage mutants (coverage-selected).
- **Disk:** keep under 15 GB. Weekly `docker system prune` of dangling layers.
- **No GPU** is needed.
