# 07 — Final System Architecture (Option B: Contract-first certifier)

## 1. Data flow

```mermaid
flowchart TD
  R[Supplied repo @ base commit] --> P0[ingest: repo profile + baseline x3 + coverage map]
  P0 -->|unsupported| X[[STOP with diagnostic]]
  P0 --> SD[seed features: N candidates, filtered for testability]
  SD --> C1[contract author]
  C1 --> V0{contract validator<br/>deterministic}
  V0 -->|fail| C1
  V0 --> AP[alt-reading probe]
  AP --> RV[independent reviewer]
  RV -->|ambiguous after 1 repair| RJ[[REJECT]]
  RV --> REF[reference implementer → P_ref patch]
  RV --> TST[test author → hidden tests tagged R-ids]
  RV --> HO[holdout generator → sealed holdout/ + hashes]
  REF --> S1[S1: Harbor oracle x2, nop x1, F2P on base, P2P on ref]
  TST --> S1
  S1 -->|fail| RJ
  S1 --> S2[S2: stubs + discovery near-misses/mutants<br/>warm-container loop, attribution]
  S2 -->|survivors, ≤2 rounds| TR[test repairer]
  TR --> S1
  S2 --> FZ[freeze tests: sha256]
  FZ --> S3[S3: holdout scoring + regression provenance<br/>+ 3 Harbor replay checks]
  S3 --> PK[P: package + harbor lint + leak scan]
  PK --> OUT[(dataset/task + evidence/certificate.json + REPORT.md)]
```

## 2. Modules (Python 3.12, one package `crucible`)

| Module | Responsibility | Key interface |
|---|---|---|
| `crucible.config` | Pinned versions, budget, models per role, thresholds | `Config.load(path)` |
| `crucible.ledger` | Append-only `ledger.jsonl`: every LLM call (role, model, input hashes, tokens, cost), every container run | `Ledger.record_llm(...)`, `Ledger.budget_ok(stage)` |
| `crucible.llm` | Anthropic SDK wrapper: role-scoped prompt builders, structured output (JSON schema), **record/replay cache** keyed by request hash, Batch API path | `LLM.call(role, inputs, schema) -> obj` |
| `crucible.flow` | Information-flow policy: allow-lists of artifact kinds per role; refuses forbidden inputs | `Flow.check(role, artifacts)` |
| `crucible.repo` | Ingest: language detection, test command, baseline ×3, flaky quarantine, coverage map (`coverage.py`), extension-point map | `RepoProfile` |
| `crucible.lang.python` | LanguageAdapter: `run_tests(paths) -> JUnit`, `mutate(diff_hunks, operators) -> [Patch]`, `protected_paths()`, `stub_variants(interfaces)` | `LanguageAdapter` (protocol) |
| `crucible.contract` | Schema, deterministic validator, instruction renderer, example harness (calls interfaces with example inputs) | `Contract.validate()`, `render_instruction()`, `run_example(impl_dir, ex)` |
| `crucible.gen` | Seed → contract → probe → review → reference → tests → near-misses → holdout | one function per role |
| `crucible.sandbox` | Warm container lifecycle; `apply(patch)`, `run(cmd, timeout)`, `reset()` via `docker exec` | `Sandbox` |
| `crucible.certify` | S1–S3 logic, attribution, denominators, statuses | `certify(task_dir) -> Certificate` |
| `crucible.harbor` | Package writer (templates for `task.toml`, Dockerfiles, `test.sh`, `export_patch.sh`); runner wrapper (`harbor run/lint/regrade` subprocess with `HARBOR_TELEMETRY=off`); `result.json` parser with validity semantics | `package(...)`, `run_oracle(...)`, `parse_job(...)` |
| `crucible.replay` | Builds a synthetic "recorded agent run" from a mutant patch and regrades it with Harbor (§4) | `replay_grade(task, patch) -> reward` |
| `crucible.profile` | Behavioural profile and dataset variation report | `profile(contract, patches)` |
| `crucible.report` | `certificate.json` → `REPORT.md`; dataset `SUMMARY.md`; funnel | — |
| `crucible.cli` | `crucible ingest | generate | certify | package | audit | experiment | report` | Typer CLI |

## 3. Harbor package layout (per task)

```
dataset/<slug>/
├── task.toml                  # template in 02 §8
├── instruction.md             # rendered from contract
├── environment/
│   ├── Dockerfile             # FROM python:3.12-slim@sha256:…; repo → /app; single commit; deps baked; /opt/crucible/export_patch.sh + BASE
│   └── repo/ …                # snapshot at base commit (or COPY from build context)
├── solution/
│   ├── solve.sh               # git apply --binary /solution/reference.patch
│   └── reference.patch
├── tests/
│   ├── Dockerfile             # FROM same base digest; pytest pinned; COPY pristine/ hidden/ test.sh run_hidden.py
│   ├── test.sh                # hardened verifier (below)
│   ├── run_hidden.py          # JUnit parse + expected-id check, runs as root after unprivileged pytest
│   ├── expected_ids.json      # every hidden + regression test id that must pass
│   ├── pristine/ …            # base repo copy (no .git)
│   └── hidden/ …              # hidden feature tests, tagged @pytest.mark.req("R1")
└── evidence/                  # NOT used by Harbor; shipped for judges
    ├── contract.yaml  certificate.json  REPORT.md  review.json
    ├── near_misses/  holdout/ (sealed)  kill_matrix.csv
    └── ledger_excerpt.jsonl
```

**Leak protection:**
- `evidence/` and `solution/` are never copied into the agent image. `environment/Dockerfile` copies only `environment/repo`.
- The packaging check enforces this with a scan of the built image: `docker run --rm <agent_image> find / -name 'hidden' -o -name 'reference.patch'`. Harbor lint's `agent-image-test-leak` rule also covers it.

**Hardened `test.sh`** (generalised from the spike that was executed in `03`):
1. `cp -a /tests/pristine /work && cd /work && git init -q && git add -A && git commit -qm base`.
2. Apply the patch: `git apply --binary --whitespace=nowarn /crucible_out/agent.patch`.
   - Patch absent or failing to apply → reward 0, reason recorded.
   - sha256 mismatch → reward 0, reason recorded.
3. Clean the tree:
   - remove symlinks that are absolute or contain `..`;
   - remove `.git`.
4. Restore protected paths from pristine:
   - the repo's test directories;
   - every `conftest.py`, `pytest.ini`, `tox.ini`, `setup.cfg [tool:pytest]` and `pyproject.toml [tool.pytest*]`, **if changed**;
   - `sitecustomize.py` and `usercustomize.py`, and any `*.pth` added under the tree are deleted;
   - add `hidden/`.
5. `chown -R nobody /work`, then run `setpriv --reuid=nobody --regid=nogroup --clear-groups` with `env -i` and a minimal PATH, `PYTHONNOUSERSITE=1`, `python -I -m pytest -p no:cacheprovider --junitxml=/tmp/jr/junit.xml <hidden + regression ids>`. The `/tmp/jr` directory is created by root with `nobody` write access to that one file only.
6. As root, run `python /tests/run_hidden.py`. It:
   - parses the JUnit;
   - requires `expected_ids ⊆ passed`;
   - writes `/logs/verifier/reward.json` (`reward` plus `req_<id>` keys);
   - writes `crucible_result.json` with per-test outcomes.

The pytest exit code is **never used**.

**Residual risk:** stated in `03` Finding 1.3.

## 4. Replay grading via `harbor job regrade` [EX on the spike fixture: see `03` Spike 8]

**Goal.** Prove that the fast warm-container loop agrees with the real Harbor verifier, without paying for agent runs.

**Mechanism:**
1. Run the oracle once and keep that job directory as a template. It contains the `/crucible_out` artifact and `manifest.json`.
2. For a mutant patch *m*, copy the template trial directory and replace `artifacts/crucible_out/agent.patch` with *m*. Update the sha256 file and the manifest's recorded size or hash, if the manifest stores them.
3. Run `harbor job regrade <copied_job> -p <task>`. The real verifier image grades *m*.

**Status:**
- [EX] At 0.26.0, `manifest.json` stores no checksums, only source, destination, type and status.
- [EX] A copied job whose `agent.patch` was replaced by a mutant (`add3` returns `a+b-c`) was regraded by the real verifier:
  - reward went 1 → 0;
  - `test_add3` failed (0 ≠ 6);
  - 19 s wall time;
  - no agent run, no API.
- **Caveat:** this depends on regrade not validating artifact integrity. That behaviour is undocumented and could change in a later Harbor release, so Harbor stays pinned at 0.26.0.
- **Fallback:** run the oracle agent with `SOLUTION_PATCH=<m>` through `--ae` (as `--ae SOLUTION=tamper` did, [EX]). That costs about 35 s per replay.

## 5. LLM usage plan (models per role)

| Role | Model (default) | Mode | Why |
|---|---|---|---|
| Seed ideation | Sonnet 5.5 | sync | Creativity matters; small volume |
| Contract author | Opus 5.5 (Sonnet fallback) | sync, adaptive thinking | Highest-leverage artifact |
| Alt-reading probe | Haiku 5.5 | Batch | Cheap, different from the author |
| Contract reviewer | Sonnet 5.5 (≠ author config) | Batch | Checks values |
| Reference implementer | Sonnet 5.5 (or claude-code headless in a container, Tier 2) | sync | Needs repo context |
| Test author | Sonnet 5.5 | sync | Interfaces + contract only |
| Near-miss (discovery) | Haiku 5.5 | Batch | Volume |
| Near-miss (holdout) | Sonnet 5.5, different template and seed | Batch | Different generator |
| Test repairer | Sonnet 5.5 | sync | Sees discovery survivors only |

Pricing is in `research/03`: Opus $4/$20, Sonnet $2/$10, Haiku $0.10/$0.50 per MTok, Batch −50%. Before any paid call, `crucible` refuses to run unless `CRUCIBLE_BUDGET_USD` is set. The ledger enforces per-stage caps.

**Record/replay.** Every response is cached by request hash under `.crucible/cache/`. `crucible --replay` runs the full pipeline offline from the cache. That is how judges can reproduce the supplied-repo run **without an API key**, and it is honest because the cache is the recorded run.

## 6. Configuration (`crucible.toml`)

```toml
[harbor]
version = "0.26.0"
telemetry = false
concurrency = 2

[budget]
usd_total = 40.0           # placeholder: set by team before any paid call
per_task_usd = 3.0

[models]
contract_author = "claude-opus-5-5"
reviewer = "claude-sonnet-5-5"
probe = "claude-haiku-5-5"
implementer = "claude-sonnet-5-5"
test_author = "claude-sonnet-5-5"
nearmiss_discovery = "claude-haiku-5-5"
nearmiss_holdout = "claude-sonnet-5-5"

[certify]
repair_rounds = 2
min_valid_nearmiss_per_req = 2
allow_weak = false
mutant_timeout_factor = 3.0
human_review_fraction = 0.2
seed = 20261118
```

## 7. Non-goals of the architecture

- No web UI. The CLI plus Markdown reports are enough; `harbor view` is used for the demo.
- No multi-language support in Tier 1.
- No RL training export.
- No registry publishing.
- No hosted sandboxes unless the local machine fails.
