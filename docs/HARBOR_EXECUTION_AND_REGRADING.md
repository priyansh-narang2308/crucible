# Harbor execution, result ingestion and regrading

All numbers below come from the final Phase C run **`clean-dabb99fb7e9b`** (commit `dabb99fb7e9b`). Its copied
evidence is in `evidence/phase-c/harbor-run/clean-dabb99fb7e9b/`. Every trial was a real `harbor` 0.26.0
job using the `oracle` or `nop` agent. **No model was called and no API spend occurred.**

## 1. How Crucible invokes Harbor

`crucible.harborx.cli.run(args: list[str], ...)` is the only route to the executable.

* It refuses a shell string (`TypeError`).
* It strips credential-shaped environment variables before the call (`*_API_KEY`,
  `ANTHROPIC*`, `CLAUDE_CODE*`, tokens, secrets).
* It sets `HARBOR_TELEMETRY=off`.
* It writes `<name>.stdout.txt`, `<name>.stderr.txt` and `<name>.invocation.json` (argv, cwd,
  rc, seconds, and the *names* of scrubbed variables).

`RunSpec.argv()` refuses any agent other than `oracle`/`nop`, and any `-m` model, unless
`live_approved=True`. Nothing in Phase C sets that flag.

Commands actually used (paths shortened to `<w>` = `build/phase-c/clean-dabb99fb7e9b`):

```
harbor lint <w>/tasks/depquota --select ALL --json
harbor run -p <w>/tasks/depquota -a oracle -o <w>/jobs --job-name t-oracle -n 1 -y -q --no-force-build --delete
harbor run -p <w>/tasks/depquota -a nop    -o <w>/jobs --job-name t-nop    -n 1 -y -q --no-force-build --delete
harbor run ... --job-name t-oracle-repeat / dq-nop-repeat          (reproducibility)
harbor run ... -a oracle --ae SOLUTION_PATCH=twin_R2_gt --job-name t-sol-twin_R2_gt
harbor job regrade <w>/jobs/t-oracle -p <w>/tasks-regrade/depquota -o <w>/jobs --job-name t-regrade -n 1
harbor run -p <w>/dataset/crucible-fixtures -a oracle|nop -n 2 ...   (dataset)
harbor run -p <task> -a claude-code -m anthropic/claude-sonnet-5-5 --print-config | --dry-run -y
```

The exact argv of every call is in `logs/*.invocation.json`.

## 2. Ingestion (`harborx.jobs.ingest_trial`)

For each trial directory, Crucible reads Harbor's `result.json` and keeps:

* the trial id, task name and task checksum;
* the agent name, version and model;
* the verifier mode, rewards, exception type, timings and Harbor's `reward_valid`.

It adds:

* `reward_valid` (Crucible's stricter rule, below);
* `invalid_reasons`;
* `error_category`;
* `outcome`: one of `pass`, `fail`, `invalid`, `infra_error` or `missing`;
* `agent_ran` (false when `timings.agent_execution` is null);
* sha256 and size of every collected artifact;
* Harbor's `artifacts/manifest.json`;
* sha256 of every verifier file.

A reward is **invalid** if any of these hold:

* no rewards were recorded;
* the `reward` key is missing;
* the reward is non-finite or outside [0, 1];
* Harbor marked it invalid;
* the exception type is unknown to Harbor's error policy.

A missing `result.json` produces `outcome = "missing"`, never success (C08
`test_missing_trial_result_is_not_success`).

| Case (experiment `invalid-reward`, `timeouts`) | Harbor `reward_valid` | Crucible | Outcome |
|---|---|---|---|
| verifier writes nothing | false (`RewardFileNotFoundError`) | invalid | invalid |
| malformed JSON | false (`VerifierOutputParseError`) | invalid | invalid |
| empty file | false (`RewardFileEmptyError`) | invalid | invalid |
| `{"reward": 1.5}` | **true** | invalid (out of range) | invalid |
| `{"score": 1}` | **true** | invalid (no `reward` key) | invalid |
| agent timeout | true (`AgentTimeoutError`) | valid, category agent | **fail** (graded) |
| verifier timeout | false (`VerifierTimeoutError`) | invalid | invalid, never a fail |
| `--cpus limit` without verifier cpus | false (`ValueError`, unknown type) | invalid | invalid |

## 3. Oracle, nop, twin and reproducibility (depquota, SYNTHETIC)

| Job | Harbor job id | Agent | Reward | Scenarios | Outcome | Trial s |
|---|---|---|---|---|---|---|
| `t-oracle` | `75005e65-a3ac-4779-9597-656f42018612` | oracle | **1** | 10/10, regression 4/4 | pass | 18.5 |
| `t-nop` | `4c20e96e-0a48-4d03-bcba-3a9dcb7037ab` | nop | **0** | 3/10 | fail | 18.1 |
| `t-oracle-repeat` | `0a4f7ca3-e142-470f-ba95-3adf687b43b9` | oracle | 1 | 10/10 | pass | 18.5 |
| `t-nop-repeat` | `6075d7fd-db88-4d86-b85d-b773ee235398` | nop | 0 | 3/10 | fail | 18.3 |
| `t-sol-twin_R2_gt` | `ff36869a-0790-499f-8393-b5e2623970c9` | oracle + `SOLUTION_PATCH=twin_R2_gt` | 0 | 6/10 (req_R2 0; req_R1 0 collaterally via S1d) | fail | |

The oracle patch collected through `[[verifier.collect]]` has sha256
`a2fc6756cf955c14801e366759e466e8903970eeb7218e75120e2d7f9ffdf849`. It is equivalent to
`solution/reference.patch`: only the abbreviated-vs-full `index` blob ids differ.

The dependency is real: the verifier test `test_describe_uses_installed_humanize` imports the
pinned `humanize==4.9.0` and passes inside Harbor's separate verifier container.

## 4. Regrading an existing recorded trial

Demonstration: re-verify the recorded `t-oracle` trial against a **modified verifier**,
`tasks-regrade/depquota`. The only change is that `tests/hidden/expected.json` S2c now expects
`remaining() == 2` (`run_phase_c_harbor.stricter_verifier`).

* Command: `harbor job regrade <w>/jobs/t-oracle -p <w>/tasks-regrade/depquota -o <w>/jobs --job-name t-regrade -n 1`.
* Harbor re-runs only verification, using the patch artifact recorded by the original trial.

| | Source (`t-oracle`) | Regraded (`t-regrade`) |
|---|---|---|
| Harbor job id | `75005e65-a3ac-4779-9597-656f42018612` | `e14fed57-ef44-4d4c-905f-b54ea6b67a1a` |
| Trial | `depquota__8PnLh3n` | `depquota__eenftva` |
| Reward | 1 (10/10) | **0** (9/10: S2c, req_R2 0) |
| `agent_execution` timing | present | **null** |
| Agent dir sha256 | `1ed7e8fd…b208` | `1ed7e8fd…b208` (identical) |
| Source job modified | — | no (`source_unchanged: true`) |
| Verifier runtime | — | 9.2 s, versus about 18 s for a full trial |

What is proven:

* the agent did not run again (`timings.agent_execution` is null; `agent_ran = false`);
* the agent directory digest of the regraded trial equals the source's;
* the source job directory is byte-identical before and after (`source_unchanged`);
* both the original and the regraded evidence are kept.

The gate `harbor_regrade_evidence` (optional in policy) records all four.

## 5. Dataset execution and aggregation

* The local dataset `dataset/crucible-fixtures/` holds two tasks, depquota and minishop.
  Each lints clean.
* It ran with `-n 2` (two trials concurrently) for oracle and nop.
* A probe `metric.py` writes a sentinel file and emits a probe key. **Neither appeared.** On
  the local-path route Harbor 0.26.0 does not load `metric.py`.
* `harborx.dataset.aggregate` therefore computes the result per (task, agent) from the
  original trial results:
  * pass rate = pass / (pass + fail);
  * invalid rewards, infrastructure errors and missing trials are reported in their own
    columns, never as agent failures;
  * timeouts, agent errors with a valid reward, and regrades are counted.

| Task | Agent | pass | fail | invalid | infra | missing | pass rate (valid) |
|---|---|---|---|---|---|---|---|
| depquota | oracle | 1 | 0 | 0 | 0 | 0 | 1.0 |
| depquota | nop | 0 | 1 | 0 | 0 | 0 | 0.0 |
| minishop | oracle | 1 | 0 | 0 | 0 | 0 | 1.0 |
| minishop | nop | 0 | 1 | 0 | 0 | 0 | 0.0 |

`metric.py` sentinel: absent. Probe metric key in Harbor stats: absent.

## 6. Certificate integration

`harborx.gates.all_gates(harbor_evidence)` produces ten gates. Nine are mandatory in
`certification.toml`; `harbor_regrade_evidence` is optional. Each gate carries PASS, WEAK,
FAIL or NOT_RUN, with the job ids and paths behind it.

`crucible certify --harbor-evidence <file>` attaches them. Without that file, every mandatory
Harbor gate is NOT_RUN and the task status is NOT_RUN, never CERTIFIED.

The depquota certificate for this run is in
`evidence/phase-c/harbor-run/clean-dabb99fb7e9b/certify/clean-dabb99fb7e9b/certificate.json`.

| Gate | Status | Reason |
|---|---|---|
| ten Harbor gates | **PASS** | job ids as above |
| reference_passes, base_fails, package_leak_scan, holdout_integrity | PASS | |
| holdout_adequacy | **NOT_RUN** | valid holdout denominator 3 < min_valid 5 (threshold not lowered) |
| policy_review | WEAK | no eligible approval of the current policy content hash (placeholder team) |
| review_independence | WEAK | the only reviewer is a model that authored the contract |
| regression_trust | WEAK | R-A: `isolated_targetable` < `independent_oracle` |
| **Task status** | **NOT_RUN** | never CERTIFIED. Without `--harbor-evidence` the nine mandatory Harbor gates are "missing (never executed)" |

## 7. Reproduce

See `evidence/phase-c/REPRODUCE.md`.
