# Harbor 0.26.0: the interfaces Crucible uses, and how they behave

Source of truth: the installed `harbor==0.26.0` (`.venv/bin/harbor`). Sources consulted:

* its CLI help, captured verbatim in `evidence/phase-c/harbor-cli/*.txt`;
* the JSON schemas it emits (`task_schema.json`, `job_schema.json`);
* its installed Python source (`harbor.models.*`);
* real jobs run from Crucible.

Nothing here comes from Harbor's main branch or docs for a later version. Where 0.26.0
behaviour is surprising, the experiment that showed it is named.

Crucible's adapter is `src/crucible/harborx/`. Crucible implements **no** agent runner,
sandbox or container manager: every trial in Phase C is a `harbor run` or `harbor job regrade`
process.

| # | Interface | 0.26.0 behaviour (verified) | Crucible use | Evidence |
|---|---|---|---|---|
| 1 | Task config & metadata | `task.toml` schema 1.4. `[metadata]` is a free-form table. Unknown keys elsewhere fail lint (`unknown-config-field`) | Provenance in `[metadata]` and `evidence/harbor_manifest.json` | C01, `task_schema.json` |
| 2 | Environment construction | Docker backend builds `environment/Dockerfile` as an `hb__<hash>` image. `--force-build` / `--no-force-build` control rebuilds. The default `--delete` removes that image after the trial, so reuse comes from the Docker build cache, not a kept image (force-build and cached timings are equal) | Pinned base digest. Repo copied to `/app` and to a root-owned base snapshot | C03, `res-forcebuild`, `res-cached` |
| 3 | Dependencies, build-time install | `[environment] network_mode` governs the build. Pinned `pip install` succeeds with `public` | `requirements.crucible.txt` (humanize==4.9.0, pytest==8.3.3) installed in both images | C03 (`test_pinned_dependency_installed_in_both_images`) |
| 4 | Separate verifiers | `[verifier] environment_mode = "separate"` builds `tests/Dockerfile` into its own container. `[verifier.environment]` has its own network/resources | Judge runs only there. The agent never sees `tests/` | C07 |
| 5 | Artifact transfer | Top-level `artifacts = [...]` paths are copied into `<trial>/artifacts/`. `[[verifier.collect]]` hooks run in the agent container before collection | `export_patch.sh` writes `/crucible_out` | C06, `artifacts/manifest.json` |
| 6 | Oracle agent | `-a oracle` runs `solution/solve.sh`. `--ae KEY=VAL` passes env | Reference patch. `SOLUTION_PATCH=twin_R2_gt` selects a twin | C04, C05 (twin) |
| 7 | Nop agent | `-a nop` does nothing | Must score 0 | C05 |
| 8 | Claude Code agent | `-a claude-code -m anthropic/<model>`. Auth from `ANTHROPIC_API_KEY` / `ANTHROPIC_AUTH_TOKEN`. `--dry-run` resolves config without running | Preflight only: `--print-config` and `--dry-run`, credentials scrubbed | `claude-code-preflight/`, `agent_auth_claude-code.txt` |
| 9 | `harbor lint` | `--select ALL --json`. 18 rules. Findings `{rule, path, message, line, column}`. rc 1 when there are findings | Mandatory gate (`harborx.lint`, `factory.TaskRejected`) | C02, `lint/*.json` |
| 10 | `harbor run` | `-p -a -m -o --job-name -n -y -q --ae --ak --allow-agent-host --cpus/--memory {limit,request,auto} --override-cpus --override-memory-mb --force-build --delete --dry-run --print-config` | argv-only builder `harborx.jobs.RunSpec.argv()`. Refuses billable agents without approval | C04, `logs/*.invocation.json` |
| 11 | Job execution | One job dir per `--job-name`: `config.json`, `result.json`, `job.log`, one dir per trial | `run_job` → `ingest_job` | all jobs |
| 12 | Job result structure | Trial `result.json`: `id, task_name, trial_name, task_checksum, agent_info, verifier_result.rewards, verifier_environment_mode, exception_info, timings, reward_valid` | `TrialRecord` keeps all of it plus artifact sha256s | C08 |
| 13 | Reward validity | Harbor's `reward_valid` comes from the exception's error policy only. A reward of **1.5** and a `reward.json` **without a `reward` key** are both accepted as valid | Crucible re-checks range, key and finiteness, and treats unknown exceptions as invalid | C09, `invalid-reward.json` |
| 14 | Error classification | `harbor.models.trial.error_policy.ERROR_POLICIES`: 58 types, each `{should_retry, should_grade, has_valid_reward}`. Unknown types fall back to `has_valid_reward=True` | `error_category()` maps them to infrastructure / verifier / agent / model_api / configuration / unknown | unit + C13 |
| 15 | Artifact collection | `artifacts/manifest.json` lists source, destination and status per path | Gate `harbor_artifact_collection` requires `status: ok` and an equivalent patch | C06, C14 |
| 16 | Job regrading | `harbor job regrade SOURCE -p TASK -o --job-name -n` re-runs only verification. Regraded trial has `timings.agent_execution = null`. Source job unchanged | `harborx.jobs.regrade` records `regraded_from`, agent-dir digests, `source_unchanged` | C10 |
| 17 | Dataset packaging | A local dataset is a directory whose child directories are tasks. `metric.py` is **not loaded** on `-p <local dir>` (only for registry package datasets) | `harborx.dataset.assemble`, Crucible aggregator | C12, `dataset.json` |
| 18 | Environment resources | `[environment] cpus/memory_mb`. Docker backend `auto` = limit. 256 MB cap kills a 700 MB written allocation (exit 137). `--cpus limit` needs a verifier-environment cpus value or raises `ValueError` | Defaults cpus=1, memory_mb=1024 | C13, `resources.json` |
| 19 | Network policies | `public`, `no-network`, `allowlist` (+ `allowed_hosts`, `--allow-agent-host`). Inference hosts are auto-allowlisted only for installed agents with a resolvable endpoint. **DNS resolves in every mode, agent and verifier** | Agent default `allowlist []`. Verifier `no-network` | C11, `network.json` |
| 20 | Job logs & trajectories | `job.log`, `<trial>/trial.log`, `<trial>/agent/` (agent logs; trajectories for model agents), `<trial>/verifier/` (`reward.json`, stdout) | Copied wholesale into evidence. Oracle/nop produce no model trajectory | `jobs/` |

## Non-obvious 0.26.0 facts that shaped the design

1. **Harbor's `reward_valid` is not a validity check on the reward value.** It is a lookup of
   the exception type in the error policy. Crucible's ingestion
   (`harborx.jobs.ingest_trial`) is therefore stricter and the two are recorded side by side
   (`harbor_reward_valid` vs `reward_valid`).
2. **Unknown exception types are "valid".** `UNKNOWN_ERROR_POLICY` has `has_valid_reward=True`.
   The `--cpus limit` experiment raised a bare `ValueError` with no reward. Crucible marks
   such a trial invalid.
3. **`metric.py` does not run on the local-path execution route.** This was reproduced with a
   probe `metric.py` that writes a sentinel file and emits a probe key. Neither appeared, so
   Crucible aggregates from the trial results itself (`harborx.dataset.aggregate`). Its
   pass rate is over valid trials only, with invalid, infrastructure and missing trials
   reported separately.
4. **Inference-host allowlisting is not universal.** The `claude-code` dry run with
   credentials scrubbed reports the endpoint as not resolved. A live trial under the default
   `allowlist []` would need `--allow-agent-host` or an explicit host. This was **not** run
   (no approved budget).
5. **`--cpus limit` and separate verifiers.** With the limit policy and no cpus value in the
   verifier environment, trial setup fails with a `ValueError`. Crucible therefore leaves the
   CPU policy at Harbor's default and uses `--override-cpus` when a cap is wanted.

## The adapter (`src/crucible/harborx/`)

| Module | Responsibility |
|---|---|
| `__init__` | `PINNED_HARBOR = "0.26.0"` |
| `cli` | Locates and version-checks the executable. Runs `harbor` with an argv list only (a string raises `TypeError`). Scrubs credentials from the environment and sets `HARBOR_TELEMETRY=off`. Writes stdout, stderr and `invocation.json` |
| `lint` | Runs `harbor lint --select ALL --json`. Classifies status as clean, findings or tool_error |
| `factory` | Packages the task, writes the manifest, lints. Raises `TaskRejected` unless lint is clean |
| `jobs` | `RunSpec` (oracle/nop only unless `live_approved`), `run_job`, `ingest_trial`/`ingest_job`, `regrade` |
| `dataset` | Local dataset assembly, the metric.py probe, the transparent aggregator |
| `gates` | Ten Harbor gates (PASS/WEAK/FAIL/NOT_RUN) with job ids and paths |
| `workflow` | `run_checks`: lint → oracle → nop → repeats → extra solutions → regrade → gates → `harbor_evidence.json` |

CLI entry points:

* `crucible harbor-check --task <dir> --workdir <dir> [--regrade-with <dir>]`;
* `crucible certify ... --harbor-evidence <harbor_evidence.json>`.
