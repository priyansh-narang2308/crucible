# 02 — Complete Harbor Capability Matrix (Harbor 0.26.0 @ `3cb6273`)

## Columns

**Class:**
- **A**: essential to Crucible.
- **B**: high-value differentiator.
- **C**: deferrable.
- **D**: unnecessary or harmful for us.

**Evidence:**
- **[EX]**: executed in `03`.
- **[SRC]**: verified in source.
- **[DOC]**: read in the docs.
- **[UV]**: unverified.

Paths for [DOC] are relative to `docs-mintlify/`. Paths for [SRC] are relative to `src/harbor/`.

**Interface** gives the exact field or command Crucible uses. A dash means Crucible does not use the capability.

## 1. Task package

| # | Capability | Class | Evidence | Interface used by Crucible / note |
|---|---|---|---|---|
| 1 | `task.toml` schema 1.4 | A | EX, DOC `tasks/configuration.mdx` | `schema_version = "1.4"` |
| 2 | `[task]` name/description/keywords/authors | A | EX | `name = "crucible/<repo>-<slug>"`; `keywords` = behavioural-profile tags |
| 3 | `[metadata]` (free-form) | A | DOC | `crucible.base_commit`, `crucible.repo_sha256`, `crucible.contract_sha256`, `crucible.evidence = "evidence/"` ("Packages tagged to their starting repo version", per the rubric) |
| 4 | `instruction.md` | A | EX | Generated from the contract: rules, interface signatures, and **verbatim contract examples** |
| 5 | `environment/Dockerfile` | A | EX | Base image pinned by digest; repo at `/app`; **one squashed commit**; pip dependencies baked in |
| 6 | `[environment].docker_image` (pre-built) | C | DOC | A later speed-up only. Building from the Dockerfile keeps the package self-contained |
| 7 | `solution/solve.sh` (oracle) | A | EX | Applies `solution/reference.patch` with `git apply --binary` |
| 8 | `tests/test.sh` → `/logs/verifier/reward.json` | A | EX | The hardened script (`03` Spike 1). Writes `{"reward": 0/1}`. Detailed results go to a separate `crucible_result.json` |
| 9 | Multi-key reward dict | B | EX (`reward`, `n_passed`) | Per-requirement keys (`req_R1` …). Keys beyond `reward` are aggregated as means [EX ds-metric] |
| 10 | `.harborignore` (tests/ and solution/ only) | B | DOC `tasks/harborignore.mdx` | Exclude caches. Also use `.dockerignore` for the build context |
| 11 | `[solution].env` | C | DOC | — |
| 12 | `[environment].workdir` | C | DOC | Leave at the default `/app` |
| 13 | `[environment].healthcheck` | C | DOC | Only if the repo needs a service, such as a DB |
| 14 | `[environment].env` | B | DOC | `PYTHONDONTWRITEBYTECODE=1`, `PIP_NO_INDEX=1` (fail fast if the agent tries pip) |
| 15 | `schema_version` lint (`invalid-task-config`, `unknown-config-field`) | A | EX | Run in the packaging check |

## 2. Separate verifier and artifacts (the critical cluster)

| # | Capability | Class | Evidence | Interface / note |
|---|---|---|---|---|
| 16 | `[verifier].environment_mode = "separate"` | A | EX | Hidden tests never enter the agent container |
| 17 | Dedicated verifier image `tests/Dockerfile` | A | EX | Bakes in `/tests/test.sh`, pristine repo, hidden tests and pinned pytest. Precedence: `[verifier.environment].docker_image` > `tests/Dockerfile` > `[environment].docker_image` > `environment/Dockerfile` [DOC `tasks/separate-verifier.mdx`] |
| 18 | `[[verifier.collect]]` hooks | A | EX, SRC `models/task/config.py` | `command = "/usr/bin/git -c core.hooksPath=/dev/null -C /app add -A && … diff --cached --binary <base> > /crucible_out/agent.patch"`, `timeout_sec = 60`. Runs in the main service after the agent finishes |
| 19 | `artifacts` (string paths) | A | EX | `artifacts = ["/crucible_out"]`. **Only this path.** Never `/app`; never under `/logs/artifacts` |
| 20 | `artifacts` with `exclude` / `destination` / `service` | D | EX (directory form) | The working-tree directory artifact silently truncates on absolute symlinks [EX] |
| 21 | Auto-collection of `/logs/artifacts` | D | DOC (deprecated) | Do not rely on it; overlapping it breaks regrade [EX] |
| 22 | Artifact sanitiser and manifest | A (as a check) | EX | Crucible reads `manifest.json` and treats any `failed` or `skipped` entry as **INVALID trial** |
| 23 | `[verifier].timeout_sec` | A | EX | Measured: 3× the baseline suite time, at least 120 s |
| 24 | `[verifier].user` | B | DOC | Use the image default (root). The test script drops privileges itself with `setpriv` [EX] |
| 25 | `[verifier].env` / `--ve K=V` | B | EX | `HARDEN=1` default; used by the regrade experiment |
| 26 | `environment_mode = "shared"` | D | DOC | Lint flags `shared-verifier`; the agent could see tests |

## 3. Network

| # | Capability | Class | Evidence | Interface / note |
|---|---|---|---|---|
| 27 | `[environment].network_mode` (public/no-network/allowlist) | A | EX | `public` for the build/setup phase only |
| 28 | Phase override `[agent].network_mode` | A | EX | `"allowlist"`, `allowed_hosts = []` (packages are pre-baked) |
| 29 | Phase override `[verifier.environment].network_mode` | A | EX | `"no-network"` |
| 30 | Automatic inference-host allow for installed agents | A | SRC `trial/trial.py` ~L300–365; **UV for claude-code** | Needed for the benchmark runs. **One paid smoke test is required** |
| 31 | `--allow-agent-host` | B | SRC | Explicit host list *replaces* auto-detection; used if the smoke test shows extra hosts are needed |
| 32 | Web tools disabled under restricted policy | B | DOC `tasks/network-policies.mdx` | Prevents agents looking up the upstream repo |
| 33 | `allow_internet` (deprecated) | D | DOC | Never use |

## 4. Resources and environments

| # | Capability | Class | Evidence | Interface / note |
|---|---|---|---|---|
| 34 | `[environment].cpus`, `memory_mb` | A | EX | `cpus = 2`, `memory_mb = 2048` (provisional). Measured against the supplied repo |
| 35 | `storage_mb` | D | DOC (unsupported on docker) | — |
| 36 | `gpus` | D | DOC | No CUDA |
| 37 | Enforcement policies and `--override-cpus/memory-mb` | C | DOC | Only if local contention forces it |
| 38 | `[agent].user` (non-root agent) | A | **UV** (lint `root-agent` seen [EX]) | Mitigates collect-hook tampering. A Tier 1 spike is required |
| 39 | Docker Compose multi-container tasks | D | DOC | Single container is enough |
| 40 | Cloud sandboxes (Daytona, Modal, E2B…) | C | DOC | Emergency fallback only; costs money and needs an account |
| 41 | `[environment].mcp_servers`, `skills_dir` | D | DOC | Would change task difficulty and confound the evaluation |
| 42 | Multi-step tasks / `multi_step_reward_strategy` | D | DOC | Out of scope (V1 P2 stretch dropped) |

## 5. Running, results, regrade

| # | Capability | Class | Evidence | Interface / note |
|---|---|---|---|---|
| 43 | `harbor run -p <task> -a oracle` | A | EX | Certification stage 1 ×2 |
| 44 | `harbor run -a nop` | A | EX | Certification stage 1 ×1; reward must be 0 and valid |
| 45 | `harbor run -a claude-code -m <model>` | A (benchmark) | **UV** | Benchmark and solvability evidence; never a gate |
| 46 | `-n` concurrency, `-k` attempts | A | EX (`-n 2`, `-n 4` parallel jobs) | `-n 2` default |
| 47 | `--agent-timeout-multiplier` | B | EX | Used to force the timeout-classification test |
| 48 | `--ae K=V` agent env | C | EX | Spike only |
| 49 | `result.json`: `verifier_result.rewards`, `exception_info`, `reward_valid` | A | EX | Parsed by `crucible.harbor.results`. Invalid rewards are excluded and counted separately |
| 50 | Error policy (retry/grade/valid) and `override_error_policy` | A / C | EX, DOC `jobs/error-classification.mdx` | Use the defaults. A timeout during certification = INCONCLUSIVE |
| 51 | `harbor job regrade <job> -p <task> [--ve]` | B | EX (1.000 → 0.000 on the tamper job) | (1) Re-score every recorded agent run after verifier hardening; (2) replay grading of holdout mutants (`07` §4): **executed** on the fixture, mutant graded 1 → 0 in 19 s (`03` Spike 8) |
| 52 | `metric.py` | D (local) | EX (ignored locally), SRC `job.py` ~L905 | Offline statistics in `crucible.stats` instead |
| 53 | `dataset.toml` / `harbor dataset` / registry publish | C | EX (init/add/sync) | Optional packaging of the final dataset; never needed for grading |
| 54 | `harbor view` | C | DOC | Demo convenience |

## 6. Quality tools

| # | Capability | Class | Evidence | Interface / note |
|---|---|---|---|---|
| 55 | `harbor lint --json --extend-select ALL` | A | EX | Hard packaging check: zero findings, except `unpinned-image`, which must be **fixed**, not waived |
| 56 | Lint `agent-image-test-leak`, `verifier-runtime-install`, `verifier-network-download` | A | EX (rules listed) | These directly protect validity |
| 57 | `harbor check -r rubric` (LLM rubric, 11 criteria) | B | **UV** (CLI help only; costs money) | Advisory evidence on a sample; a custom rubric can add contract-specific criteria |
| 58 | `harbor analyze --failing` | B | **UV** | Triage of benchmark failures ("task fault vs agent fault"); advisory |
| 59 | Adapters (featurebench, swesmith, swebench…) | C | DOC adapters list | Tier 3 audit mode: run Crucible's verifier audit on adapted external tasks |
| 60 | Telemetry (PostHog, on by default) | A (to **disable**) | DOC `telemetry/telemetry.mdx` | `HARBOR_TELEMETRY=off` in every Crucible invocation and in the README |

## 7. The seven critical investigations — answers

| Investigation | Answer | Evidence |
|---|---|---|
| **Artifact transfer** | Collect-hook binary patch into `/crucible_out` is reliable for edits, new files, deletions, renames, exec bits and binaries. A directory artifact of `/app` is **unsafe** | [EX] Spike 1 |
| **Packaging** | Schema 1.4 with separate verifier and a dedicated image validates and runs. Lint is clean except opt-in pinning/root rules | [EX] Spike 2 |
| **Network** | Phase policies work on Docker Desktop for Mac. The agent allowlist excludes unlisted hosts. The no-network verifier blocks all. Inference auto-allow is conditional | [EX] + [SRC]; claude-code path [UV] |
| **Tools** | Lint, oracle, nop and regrade work. `check`/`analyze` not executed (cost) | [EX]/[UV] |
| **Metrics** | `metric.py` is not used for local datasets. Compute offline. Watch reward-validity semantics | [EX] Spike 5 |
| **Regrade** | Works without credentials, re-scores, refuses incomplete artifacts | [EX] Spike 6 |
| **Resources** | About 35 s of overhead per trial with cached images. The VM has 7.75 GiB. Per-mutant trials are infeasible, so use a warm-container loop | [EX] Spike 7 |

## 8. Minimal Crucible `task.toml` (the target template)

```toml
schema_version = "1.4"
artifacts = ["/crucible_out"]

[task]
name = "crucible/REPO-SLUG"
description = "One-line feature summary (generated from contract)."
keywords = ["kind:validation-rule", "kind:state-transition", "interacts:existing-pricing"]

[metadata]
crucible_version = "0.1.0"
base_commit = "<sha of supplied repo>"
contract_sha256 = "<sha256 of contract.yaml>"
evidence_dir = "evidence/"

[environment]
network_mode = "public"          # build/setup only
cpus = 2
memory_mb = 2048

[agent]
timeout_sec = 1800
network_mode = "allowlist"
allowed_hosts = []               # inference host auto-added for installed agents [SRC]; verify [UV]
user = "agent"                   # non-root [UV: Tier-1 spike]

[verifier]
environment_mode = "separate"
timeout_sec = 600

[[verifier.collect]]
command = "/opt/crucible/export_patch.sh"   # baked into the agent image, root-owned, 0755
timeout_sec = 60

[verifier.environment]
network_mode = "no-network"
```

`export_patch.sh` (in the agent image, owned by root):

```sh
set -eu
rm -rf /crucible_out && mkdir -p /crucible_out
G="/usr/bin/git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C /app"
$G add -A
$G diff --cached --binary "$(cat /opt/crucible/BASE)" > /crucible_out/agent.patch
$G ls-files --others --ignored --exclude-standard > /crucible_out/ignored_untracked.txt || true
sha256sum /crucible_out/agent.patch > /crucible_out/agent.patch.sha256
```
