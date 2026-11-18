# Reproducing Phase C

Requirements:

* macOS or Linux with Docker running;
* Python 3.12;
* `harbor==0.26.0` in `.venv`. Any other version is refused by `crucible.harborx.cli.require_pinned`.

No API key is needed, and none is used: every trial runs the `oracle` or `nop` agent, and
credentials are scrubbed from Harbor's environment.

Nothing here prunes Docker. Harbor's default `--delete` removes only the environment it built
for each trial: its containers and its own `hb__*` image. Images belonging to other projects
are untouched. The Docker build cache is kept, so rebuilds are fast.

```bash
git checkout dabb99fb7e9b36c07611c959a9de89641f1a028d
uv sync            # installs pyyaml plus the dev group (pytest==8.3.3, harbor==0.26.0) into .venv

# 1. clean-commit test evidence (refuses a dirty tree; writes evidence/phase-c/runs/<commit12>/)
.venv/bin/python scripts/run_phase_c_suites.py

# 2. Harbor workflow on the SYNTHETIC depquota fixture: package + lint + oracle + nop + repeats
#    + wrong twin + regrade + gates + certificate
.venv/bin/python scripts/run_phase_c_harbor.py --run-id <run_id>

# 3. experiments: invalid rewards, timeouts, network, resources, dataset, claude-code preflight
.venv/bin/python scripts/run_phase_c_experiments.py --run-id <run_id>

# 4. copy the run into evidence/phase-c/harbor-run/<run_id>/ (redacted; refuses to overwrite)
.venv/bin/python scripts/build_phase_c_evidence.py --run-id <run_id>
```

Expected results:

* gates: all ten Harbor gates PASS;
* oracle reward 1, nop reward 0, both repeats identical;
* `twin_R2_gt` reward 0;
* regrade 1 → 0 with the agent not re-run;
* depquota certificate **NOT_RUN** (holdout denominator 3 < 5). Policy, review and
  regression-trust gates are WEAK, so the task is never CERTIFIED.

Run ids and job ids differ between runs. Rewards, gate statuses and per-scenario results do
not.

Directory map of `harbor-run/<run_id>/`:

| Path | Contents |
|---|---|
| `tasks/depquota/`, `tasks/minishop/` | generated Harbor packages (`tests/hidden/*` replaced by sha256 placeholders) |
| `tasks-regrade/depquota/` | the modified verifier used for the regrade demo |
| `lint/` | `harbor lint --json` output, stdout/stderr, invocation |
| `logs/` | every Harbor invocation (argv, rc, stdout/stderr) and Crucible's ingested record per job |
| `jobs/<job>/` | Harbor's own job and trial directories: `result.json`, `trial.log`, `agent/`, `artifacts/crucible_out/agent.patch`, `verifier/reward.json`, `verifier/crucible_result.json`, `verifier/test-stdout.txt` |
| `harbor_evidence.json` | the gate inputs and the ten Harbor gates |
| `experiments/*.json` | invalid-reward, timeouts, network, resources, dataset, claude-code |
| `claude-code-preflight/` | `--print-config` and `--dry-run` output (nothing ran) |
| `dataset/crucible-fixtures/` | the two-task dataset including the probe `metric.py` |
| `certify/<run_id>/certificate.json` | Crucible certificate with the Harbor gates attached, plus the hash-only holdout ledger |

Redactions:

* repository path → `<repo>`;
* home directory → `~`;
* e-mail addresses and credential-shaped strings are replaced.

The Crucible holdout (sealed mutants) and the repair packet are not copied.
