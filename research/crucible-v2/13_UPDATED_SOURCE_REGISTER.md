# 13 — Updated Source Register (V2)

**Access dates:** 17–18 Nov 2026.

**Status labels:**
- **Executed**: we ran it.
- **Source**: we read the code at the pinned commit.
- **Read**: we read the primary document.
- **Abstract/README**: we read only the abstract or README.

The V1 register (`research/11`) is still valid, except for the corrections marked here.

## 1. Harbor

| # | Source | Location | Used for | Status |
|---|---|---|---|---|
| H1 | Harbor 0.26.0 (PyPI) | `pip install harbor==0.26.0` | All spikes | Executed |
| H2 | Harbor repo at tag `v0.26.0` = commit `3cb627394b95d3ae605f31e0d694edf508cf4b7b` | https://github.com/harbor-framework/harbor/tree/v0.26.0 | Source citations in V2 | Source |
| H3 | `docs-mintlify/tasks/configuration.mdx` (same commit) | repo path | task.toml schema 1.4 fields | Read |
| H4 | `docs-mintlify/tasks/separate-verifier.mdx` | repo path | Image precedence; artifact restore; sanitiser claims (**contradicted by H1 for absolute symlinks**) | Read + Executed |
| H5 | `docs-mintlify/tasks/network-policies.mdx` | repo path | Modes, phase overrides, provider grid, inference host | Read + Executed |
| H6 | `docs-mintlify/jobs/error-classification.mdx` | repo path | retry/grade/valid policy | Read + Executed |
| H7 | `docs-mintlify/datasets/metrics.mdx` | repo path | `metric.py` claim (**contradicted for local datasets**) | Read + Executed |
| H8 | `docs-mintlify/telemetry/telemetry.mdx` | repo path | Telemetry default-on and opt-out | Read |
| H9 | `src/harbor/trial/artifact_handler.py` (~L344) | repo path | `AbsoluteLinkError` abort | Source + Executed |
| H10 | `src/harbor/trial/trial.py` (~L300–365), `trial/network_policy.py` | repo path | Inference-host auto-allow conditions | Source |
| H11 | `src/harbor/agents/agent_auth_resolution.py` (~L68) | repo path | Default Anthropic endpoint | Source |
| H12 | `src/harbor/job.py` (~L905–920), `job_plan.py` (~L242–260) | repo path | `metric.py` only for registry packages | Source |
| H13 | `src/harbor/models/task/config.py` (~L780) | repo path | `[[verifier.collect]]` semantics | Source |
| H14 | `src/harbor/cli/quality_checker/default-rubric.toml` | repo path | 11 `harbor check` criteria | Source |
| H15 | `examples/tasks/hello-world` | repo path | Verifier runtime install → timeout | Executed |
| H16 | Harbor homepage | https://www.harborframework.com/ | Linked from the Track 1 brief | Read (V1) |

**Correction to V1:** V1 cited `main` @ `11980e05…` (post-release). V2 cites tag `v0.26.0` only.

## 2. Spike evidence (this folder)

| # | Evidence | Path |
|---|---|---|
| E1 | Harbor version and commit | `spike-evidence/HARBOR_VERSION.txt` |
| E2 | Spike task (fixture) | `spike-evidence/spike-task-xfer/` |
| E3 | Directory-artifact truncation | `spike-evidence/jobs/xfer-good-naive/`, `xfer_good_naive.log` |
| E4 | Tamper matrix | `jobs/m-good-hard`, `m-tamper-naive`, `m-tamper-hard`, `m-nop-hard` + logs |
| E5 | Regrade (refusal + re-score) | `regrade.log`, `regrade2.log`, `jobs/m-tamper-naive-regraded-hard` |
| E6 | Replay grading of injected mutant | `replay_mutant.log`, `jobs/replay-mutant-regraded/` |
| E7 | Agent-timeout classification | `m_agent_timeout.log`, `jobs/m-agent-timeout` |
| E8 | metric.py ignored locally | `ds_metric*.log`, `jobs/ds-metric*`, `metric_spike.py` |
| E9 | Lint output | `lint_xfer.txt`, `lint_xfer.json` |
| E10 | Resources | `docker_df.txt`, `host_df.txt`, `concurrency_stats.txt`, `spike_images.txt` |
| E11 | Upstream hello-world oracle timeout | `hw_oracle.log`, `jobs/hw-oracle` |

## 3. Prior work

| # | Work | URL | Status | Key facts used |
|---|---|---|---|---|
| P1 | SWE-ABS (ICML 2026) | https://arxiv.org/abs/2603.00520 · https://github.com/OpenAgentEval/SWE-ABS | Abstract/README | 50.2% strengthened; 19.71% of passing patches rejected; 78.80% → 62.20% |
| P2 | SWE-Mutation | https://arxiv.org/abs/2605.22175 | Abstract | 2,636 mutants / 800 instances |
| P3 | UTBoost (ACL 2025, pp. 3762–3774) | ACL Anthology, ACL 2025 main volume | Read (PDF) | 26/500, 92/584; Lite 23/300, 170/599; rank changes 40.9% / 24.4% |
| P4 | FeatureBench | https://arxiv.org/abs/2602.10975 | Read | 200 tasks, 24 repos; best 12.5% |
| P5 | FeatBench | https://arxiv.org/abs/2509.22237 | Read | 157 tasks; 73.6% of failures are regressions |
| P6 | SWE-smith | https://arxiv.org/abs/2504.21798 | Read | ~50k instances; 50.1% yield |
| P7 | MutGen | https://arxiv.org/abs/2506.02954 | Read | 100% coverage / 4% MS case; 89.5% / 89.1% |
| P8 | Terminal-Bench 2.0 | https://arxiv.org/abs/2601.11868 | Read (sections) | 89 of 229 tasks; oracle/dummy/exploit checks |
| P9 | Benchmarks as Software | https://arxiv.org/abs/2611.08417 | Abstract | 28/89 tasks with issues; 57% mismatch |
| P10 | N-Version Programming with Coding Agents | https://arxiv.org/abs/2606.20158 | Abstract + results | z = 29.20; φ = 1 for ~55% of pairs |
| P11 | Red Hat enterprise SWE-bench | https://next.redhat.com/2026/10/21/red-hat-enterprise-specific-benchmarks-for-coding-agents-swe-bench/ | Read (blog) | ~7% of synthetic tasks survived validation |
| P12 | GateTruth | https://arxiv.org/pdf/2608.12635 | Abstract | Equivalent-mutant exclusion lists unreliable |
| P13 | Knight & Leveson (1986), "An experimental evaluation of the assumption of independence in multiversion programming", IEEE TSE 12(1) | — | Background (not re-read) | Classic correlated-failure result |

## 4. Event and pricing

| # | Source | URL | Status |
|---|---|---|---|
| X1 | Innodata hackathon event page (Track 1 brief + rubric) | https://hack2skill.com/event/innodata/ | Read in browser (V1, `research/01`) |
| X2 | Anthropic pricing (Opus 5.5 $4/$20; Sonnet 5.5 $2/$10; Haiku 5.5 $0.10/$0.50 per MTok; Batch −50%) | Anthropic docs (V1, `research/03`) | Read (V1) |
