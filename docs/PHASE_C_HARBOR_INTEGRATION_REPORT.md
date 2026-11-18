# Phase C: Harbor first-class integration report

**Final evidence run:** commit `dabb99fb7e9b36c07611c959a9de89641f1a028d`. The working tree
was **clean** before and after.

* Source tree sha256 (git archive): recorded in `evidence/phase-c/runs/dabb99fb7e9b/summary.json`.
* Python 3.12, Harbor **0.26.0**.
* Harbor build dir `build/phase-c/clean-dabb99fb7e9b`, copied (redacted) to
  `evidence/phase-c/harbor-run/clean-dabb99fb7e9b/`.
* **Agents used: `oracle` and `nop` only. Model calls: 0. API spend: $0.**

All tests pass: **324 passed, 0 failed, 0 skipped** across 11 suites.

| Suite | Tests |
|---|---|
| unit | 116 |
| role/information flow | 18 |
| holdout integrity | 27 |
| reviewer independence | 22 |
| repair replay | 14 |
| security attacks | 38 |
| Docker verifier | 14 |
| e2e CLI | 4 |
| policy approval | 12 |
| Harbor Phase A regression | 9 |
| **Phase C Harbor integration, 14 categories** | **54** |

## Section 1: pre-flight corrections

| Item | Done | Tests |
|---|---|---|
| Policy approval | Approvers must be registered humans with role `policy_approver`. Placeholders are refused. Each approval is bound to the policy content sha256 (minus `[review]`), so any threshold change invalidates it. The log is a hash-chained JSONL (`policy_approvals.jsonl`), with history kept and revocations recorded. The legacy `approved_by` keys are refused | `tests/policy` (12) |
| Repaired-contract adjudication | `team.contract_authors` combines team.toml, `authorship.json`, the parent contract's authors and the repairer. Review resolution uses it and refuses when authorship is unknown. Certification writes `authorship.json` lineage | `tests/reviewers`, `tests/repair` |
| Evidence provenance | `scripts/run_phase_c_suites.py` refuses a dirty tree, refuses to overwrite a run, and records commit, tree, source sha256, Python, Harbor, Docker and image ids, and counts. `evidence/phase-b` is untouched | `evidence/phase-c/runs/dabb99fb7e9b/` |

## Exit criteria

| # | Criterion | Met | Evidence |
|---|---|---|---|
| 1 | Harbor 0.26.0 invoked from Crucible | yes | `harborx.cli.run` (argv only, pinned version) |
| 2 | Lint is a mandatory gate | yes | `factory.TaskRejected`; C02, including injected-finding rejection |
| 3 | Dependency-bearing env through Harbor | yes | depquota (`humanize==4.9.0`), C03 |
| 4 | Oracle reward 1 | yes | job `75005e65…`, 10/10 scenarios |
| 5 | Nop reward 0 | yes | job `4c20e96e…`; twin also 0 |
| 6 | Separate verifier gets the complete patch | yes | collect hook → artifacts; patch equivalent to the reference (C06/C07) |
| 7 | Results ingested correctly | yes | C08; invalid-reward handling C09 |
| 8 | Regrade of a recorded trial | yes | `e14fed57…`: 1 → 0, agent not re-run, source unchanged |
| 9 | Network behaviour recorded | yes | C11, `network.json` (including the ICMP finding) |
| 10 | Mandatory results preserved | yes | `evidence/phase-c/harbor-run/…` (816 files, redacted) |
| 11 | Final run reproducible | yes | repeats identical; `evidence/phase-c/REPRODUCE.md` |
| 12 | Limitations documented | yes | `PHASE_C_RISK_REGISTER.md` |

## Final report

### 1. What Harbor functionality is genuinely integrated

The adapter lives in `src/crucible/harborx/`.

* **Packaging:** schema 1.4 `task.toml`, provenance in `[metadata]` plus a manifest.
* **Lint gate:** `harbor lint --select ALL --json`.
* **Jobs:** `harbor run` for oracle and nop, `--ae` solution selection, resource overrides.
* **Patch transfer:** `[[verifier.collect]]` plus `artifacts`.
* **Verification:** separate verifier environment.
* **Ingestion and regrading:** result ingestion with stricter validity checks; `harbor job regrade`.
* **Datasets:** local datasets with `-n 2`.
* **Claude Code preflight:** `--print-config` and `--dry-run` only.
* **Certificate:** ten Harbor gates, nine of them mandatory.
* **CLI:** `crucible harbor-check` and `certify --harbor-evidence`.

Crucible has no runner or sandbox of its own.

### 2. Executed vs mocked

Every integration test drives the real `harbor` executable and Docker.

* 28 Harbor jobs in the final run, plus 2 Claude Code preflight invocations (dry, nothing run).
* Mocks appear only in `tests/unit/test_harborx_unit.py`: pure functions with hand-made dicts,
  labelled as such.
* **No live coding agent ran.** A Claude Code trial was not run (no approved budget).

### 3. Oracle and nop

* Oracle: reward 1, 10/10 scenarios, 4/4 regression tests. The repeat matches.
* Nop: reward 0 (3/10). The repeat matches.
* The wrong twin `twin_R2_gt` scores 0.

### 4. Dependency-bearing task

depquota is a SYNTHETIC fixture:

* src layout, pinned `humanize==4.9.0` and `pytest==8.3.3`;
* built by Harbor, with the dependency installed in both the agent and verifier images;
* `test_describe_uses_installed_humanize` passes in the separate verifier.

### 5. Regrade

The recorded oracle trial was re-verified against a stricter verifier (`t-regrade`):

* reward 1 → 0;
* `agent_execution` is null;
* the agent dir digest is identical;
* the source job is unchanged;
* both sets of evidence are kept.

### 6. Lint

* depquota and minishop are **clean** under `--select ALL`: rc 0, `[]` findings.
* Injected `unknown-config-field` and root-agent edits are rejected, and the factory raises
  `TaskRejected`.
* A clean lint is never treated as behavioural evidence.

### 7. Harbor commands used

```
harbor lint <task> --select ALL --json
harbor run -p <task> -a oracle|nop -o <jobs> --job-name <n> -n 1 -y -q --no-force-build --delete [--ae SOLUTION_PATCH=twin_R2_gt] [--override-cpus 0.5 --override-memory-mb 512] [--cpus limit] [--force-build] [--allow-agent-host example.com]
harbor job regrade <jobs>/t-oracle -p <tasks-regrade>/depquota -o <jobs> --job-name t-regrade -n 1
harbor run -p <dataset dir> -a oracle|nop -n 2 ...
harbor run -p <task> -a claude-code -m anthropic/claude-sonnet-5-5 --print-config | --dry-run -y
```

The exact argv of each call is in `logs/*.invocation.json`.

### 8. Evidence and reproduction

* `evidence/phase-c/runs/dabb99fb7e9b/`: suites, JUnit and provenance.
* `evidence/phase-c/harbor-run/clean-dabb99fb7e9b/`: tasks (answer keys hash-only), lint,
  logs, jobs (results, patches, verifier outputs), experiments, dataset, preflight,
  certificate.
* `evidence/phase-c/harbor-cli/`: 0.26.0 help and schemas.
* `evidence/phase-c/REPRODUCE.md`.

Redaction audit: clean. The repository path and home directory are replaced, and no e-mail
addresses or secrets remain. The Crucible holdout contents are not included.

**Process note.** The Harbor evidence comes from the clean-commit suite run itself. A
separate harbor/experiments run was skipped to save time; the repeat jobs inside the run
already show the results reproduce.

After the run I fixed one bug in the Claude Code preflight (a relative task path). It was
re-run against the same build dir and the fix is committed separately. It affects only that
dry run.

### 9. Security and network limitations

* **ICMP egress (new, open):** echo to 1.1.1.1 gets a reply from the agent in **every** mode,
  including `no-network`.
* **DNS (open, widened):** names resolve in every mode, for both the agent and the verifier.
* HTTP(S) policies hold as configured:
  * the default `allowlist []` blocks;
  * `allowlist` and `--allow-agent-host` open only the listed host;
  * the verifier is offline.
* **Memory:** the 256 MB cap is enforced (exit 137).
* **Harbor reward validity:** Harbor accepts out-of-range and key-less rewards, and treats
  unknown exceptions as valid. Crucible rejects all three.
* **R-A is open and capped:** `regression_trust` is WEAK, so CERTIFIED is impossible.
  Thresholds were not lowered.

### 10. Remaining organiser-repository dependencies

* No organiser repository was used or downloaded. Everything is SYNTHETIC/FIXTURE.
* Still needed:
  * a separate integration run against that repository, recording its identity and licence;
  * real registered reviewers and approvers in `team.toml`;
  * a holdout large enough for the denominator;
  * an approved budget for the first live Claude Code trial. That trial needs an explicit
    inference-host allowlist, because the endpoint is "not resolved" in the dry run.

### 11. GO / NO-GO for Phase D

**GO, with conditions.** The full workflow is demonstrated on real Harbor:

create task → lint → hand to Harbor → oracle/nop/twin → separate verifier → ingest → regrade → gates → certificate.

Conditions:

* treat ICMP and DNS egress as open (R-B, R-B2);
* do not claim CERTIFIED while R-A, the placeholder team and the holdout size remain;
* any live agent trial requires an explicit budget approval first.
