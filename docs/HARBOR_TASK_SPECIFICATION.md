# Crucible → Harbor 0.26.0 task specification

Status: Phase C. Applies to tasks built by `crucible.harborx.factory.build_harbor_task`,
which wraps `crucible.package.build_task`. Pinned Harbor: **0.26.0**
(`crucible.harborx.PINNED_HARBOR`; `harborx.cli.require_pinned` refuses any other version).

Every statement below was checked against Harbor 0.26.0 itself: its CLI help, its
JSON schema (`evidence/phase-c/harbor-cli/task_schema.json`), `harbor lint --select ALL`, and
real jobs. Nothing here relies on unreleased or undocumented Harbor behaviour.

## 1. Directory layout

```
<task>/
  task.toml                     Harbor config (schema_version "1.4")
  instruction.md                the ONLY agent-visible task text (public scenarios only)
  environment/
    Dockerfile                  agent image: pinned base digest, pinned requirements, /app = repo
    repo/                       starting repository snapshot (git-tracked files only)
    requirements.crucible.txt   resolved, pinned third-party requirements
    export_patch.sh             root-owned collect hook (see §4)
  solution/
    solve.sh                    oracle: applies /solution/${SOLUTION_PATCH:-reference}.patch
    reference.patch             reference implementation as a binary git diff
    <twin>.patch                optional extra solutions (wrong-by-design twins) for experiments
  tests/                        never mounted into the agent container
    Dockerfile                  separate verifier image
    test.sh                     Harbor verifier entry point -> /tests/crucible/judge.py
    crucible/                   judge, runner, pytest launcher, regression ids, protected paths
    hidden/                     scenarios.json + expected.json (the answer key)
    pristine/                   pristine copy of the starting repo for the verifier
  evidence/
    contract.yaml               contract the hidden suite was generated from
    provenance.json             package-time provenance
    harbor_manifest.json        full provenance (§3)
```

`tests/` and `solution/` are Harbor's own convention: neither is present in the agent
container. Two checks enforce this:

* C01 (`test_hidden_suite_not_in_agent_context`) checks the packaged `environment/` for
  `expected.json`, `scenarios.json`, `judge.py` and `contract.yaml`.
* The oracle writes `agent/hidden_probe.txt` on every run, a filesystem search from inside the
  running agent container. `tests/harbor/test_harbor_fixture.py` asserts it finds none of
  those files, nor `/tests` or `/evidence`.

## 2. task.toml

Only fields that exist in Harbor 0.26.0's task schema are written. Provenance goes in
`[metadata]`, which the schema defines as a free-form table. `harbor lint --select ALL` on the
packaged task reports no `unknown-config-field` or any other finding.

| Section | Field | Value | Why |
|---|---|---|---|
| top | `schema_version` | `"1.4"` | current 0.26.0 schema |
| top | `artifacts` | `["/crucible_out"]` | Harbor copies the exported patch into the trial dir |
| `[task]` | `name`, `description`, `keywords` | from contract | `kind:<requirement-kind>` keywords |
| `[metadata]` | `crucible_version`, `contract_sha256`, `repo_*`, `lockfiles_sha256`, `base_image`, `harbor_version`, `crucible_commit` | provenance | `crucible_commit` carries `+dirty` when built from a dirty tree |
| `[environment]` | `network_mode = "public"` | build time | image build installs pinned requirements |
| `[environment]` | `cpus = 1`, `memory_mb = 1024` | resource request | enforced by Harbor's Docker backend (memory proven, §C-RES) |
| `[agent]` | `timeout_sec = 600` | | |
| `[agent]` | `network_mode = "allowlist"`, `allowed_hosts = []` | | default: no egress (DNS still resolves, risk R-B) |
| `[agent]` | `user = "agent"` | uid 1000 | the agent cannot write root-owned `/opt/crucible` |
| `[verifier]` | `environment_mode = "separate"` | | judge runs in its own container built from `tests/Dockerfile` |
| `[verifier]` | `timeout_sec = 300` | | a verifier timeout is an INVALID reward, never a fail |
| `[[verifier.collect]]` | `/opt/crucible/export_patch.sh`, `user = "root"` | | patch export after the agent stops |
| `[verifier.environment]` | `network_mode = "no-network"` | | verifier is offline (proven) |

## 3. Provenance manifest (`evidence/harbor_manifest.json`, schema `crucible-harbor-manifest/1`)

`task_id`, `harbor_task_name`, `certification_run_id`, `contract_sha256`, `task_toml_sha256`,
`starting_repository{commit, dirty, subpath, tree_sha256}`, `environment{base_image (digest),
requirements, requirements_sha256, agent_dockerfile_sha256, verifier_dockerfile_sha256,
environment_tree_sha256, verifier_tree_sha256, import_roots}`, `harbor_version`,
`harbor_pinned`, `crucible_version`, `crucible_commit`, `label`, and `lint{status, selection,
returncode, findings, json_path}`.

## 4. Patch export (`[[verifier.collect]]`)

`export_patch.sh` runs as root in the agent container after the agent finishes. It:
1. kills every process owned by the agent uid (no lingering writer);
2. builds a fresh bare git dir outside `/app`, so the agent's `.git` config, hooks, filters,
   attributes and excludes are never consulted;
3. restores `.gitignore` files from the root-owned base snapshot;
4. writes `/crucible_out/agent.patch` (binary diff against the base snapshot),
   `agent.patch.sha256`, `ignored_untracked.txt` and `export.ok`.

Harbor copies `/crucible_out` into `<trial>/artifacts/` (C05/C08 verify it, including a
patch equivalent to the reference for the oracle; see `harborx.gates.patches_equivalent`).

## 5. Verifier contract

`tests/test.sh` runs `python3 -I /tests/crucible/judge.py --tests /tests --patch-dir
/crucible_out --out /logs/verifier`. The judge applies the patch to a pristine copy, runs the
regression ids and hidden scenarios, and writes:

* `/logs/verifier/reward.json`: `{"reward": 0|1, ...}`, with per-requirement keys `req_<id>`
* `/logs/verifier/crucible_result.json`: per-scenario detail

Crucible's ingestion (`harborx.jobs.ingest_trial`) treats a reward as **invalid** when:
rewards are missing; the `reward` key is missing; the reward is non-finite or outside [0, 1];
Harbor marked it invalid; or the trial's exception type is unknown to Harbor's error policy.
An invalid reward is never counted as a pass or a fail (§C-INV).

## 6. Lint gate

`harborx.lint.lint` runs `harbor lint <task> --select ALL --json` and classifies findings
against the 18 rules of 0.26.0 (security vs reproducibility). The factory raises
`TaskRejected` unless the status is `clean`. A `tool_error` (non-JSON output, unknown rc) is a
rejection too, never a pass.

## 7. What a task is not allowed to contain

* any task.toml key outside the 0.26.0 schema (except under `[metadata]`);
* agent-visible scenario expectations (only `visibility: public` scenarios reach
  `instruction.md`; `package.rebuild_hidden_suite` refuses to change it);
* unpinned base images or requirements;
* credentials. `harborx.cli.scrubbed_env` removes credential-shaped variables before every
  Harbor call.
