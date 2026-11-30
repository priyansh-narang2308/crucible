# 03 — Harbor Execution Spikes (executed 18 Nov 2026)

**Status labels used in all V2 documents**
- **[EX]** Executed locally; evidence file cited.
- **[SRC]** Verified by reading Harbor source at the pinned tag.
- **[DOC]** Read in Harbor documentation at the pinned tag.
- **[PAPER]** Read in the primary paper (section or table cited).
- **[EI]** Our engineering inference.
- **[UV]** Unverified.

## 0. Exact versions (pinned)

| Item | Value | How established |
|---|---|---|
| Harbor | **0.26.0** (PyPI), tag `v0.26.0` → commit **`3cb627394b95d3ae605f31e0d694edf508cf4b7b`** (13 Nov 2026). The annotated tag object is `e916831b…` | `uv pip install harbor==0.26.0`; `harbor --version` → `0.26.0`; `git clone --branch v0.26.0` **[EX]** |
| Docs read | `docs-mintlify/` at the same commit (not the live website) | **[DOC]** |
| Earlier dossier clone | `main` @ `11980e05…` (17 Nov). **Not** the release. Every V1 citation of "source" refers to this post-release commit | V1 error, corrected here |
| Docker | Client/Server 29.9.3, Docker Desktop on macOS (Apple M4). Docker VM: **10 CPUs, 7.75 GiB RAM** (not the host's 16 GB) | `docker info` **[EX]** |
| Python for Harbor | 3.12 in an isolated `uv` venv inside the session scratchpad (outside the project) | **[EX]** |
| API spend | **US$0.** No model-backed agent, `harbor check` or `harbor analyze` was run, because no budget is configured | — |

Evidence lives in `research/crucible-v2/spike-evidence/`. It holds the spike task, the logs, and each job's `result.json`, verifier outputs and artifact manifests. The spike repository is a **fixture**: about 10 lines of Python, built only to probe Harbor. It is not a stand-in for the supplied repository.

**Privacy note:** Harbor telemetry is **on by default**. It sends job-level events (agents, models, counts, outcome, duration) to PostHog. Per the docs, it does not send paths, task names, prompts or identities (`docs-mintlify/telemetry/telemetry.mdx`) **[DOC]**. Our spike runs sent these events. From now on, set `HARBOR_TELEMETRY=off` for every Crucible run.

---

## Spike 1 — Separate verifier and artifact transfer (the critical one)

### Design
- **The simulated agent:** the Oracle agent running `solution/solve.sh`. In one session it:
  - modifies a tracked file (`calc.py`);
  - adds an untracked module (`newmod.py`);
  - deletes `to_delete.py`;
  - renames `old_name.py` to `new_name.py` (a plain `mv`, not `git mv`);
  - creates an executable `tool.sh` (mode 755) and a 1 KiB binary `blob.bin`;
  - writes a git-ignored output, `build/out.txt`;
  - creates a symlink pointing outside the tree (`leak_outside -> /etc/hostname`) and one inside it (`link_inside -> calc.py`);
  - creates a setuid file (`suid.sh`, mode 4755);
  - **rewrites the repo's own visible test** to `assert True`.
- **The verifier:** separate mode with a dedicated image (`tests/Dockerfile`). The image bakes in the hidden tests, a pristine copy of the base repo, and a probe that reports what actually arrived.
- **Two transfer routes were tried:**
  - **Route D:** a directory artifact, `{source="/app", exclude=[".git","__pycache__"]}`.
  - **Route P:** a `[[verifier.collect]]` hook that runs inside the agent container *after* the agent finishes:
    ```
    rm -rf /crucible_out && mkdir -p /crucible_out && cd /app && git add -A && git diff --cached --binary > /crucible_out/agent.patch
    ```
    The task declares `artifacts = ["/crucible_out"]`. The verifier runs `git apply --binary` onto its pristine copy.

The spike task is at `spike-evidence/spike-task-xfer/`.

### Results [EX]

| Change | Route D: `/app` directory artifact | Route P: collect-hook `git add -A && git diff --cached --binary` |
|---|---|---|
| Modified tracked file | Transferred | Transferred |
| New untracked file | Transferred | **Transferred.** `git add -A` stages untracked files; a plain `git diff` would **not** |
| Deleted file | Absent in verifier (verifier image had no `/app`) | Deletion applied |
| Rename (plain `mv`) | Transferred | Applied as delete plus add |
| Executable bit (`tool.sh`, 755) | **File missing: collection aborted before it** (see below) | **0755 preserved** |
| Binary (`blob.bin`) | Transferred; sha256 matched | Transferred via `--binary`; the hidden binary test passed |
| Setuid (`suid.sh`, 4755) | Cleared to 0755 by Harbor's sanitiser | Recorded by git as 0755 (git cannot represent setuid) |
| Git-ignored output (`build/out.txt`) | Transferred (unwanted noise) | **Not** transferred (desired) |
| Symlink inside the tree | Kept | Kept |
| Symlink pointing outside | **Collection of the whole `/app` artifact failed** (below) | Carried in the patch as a symlink; **our verifier must remove it** (it did: `sanitize.log`) |
| Agent's edit of a visible repo test | Transferred | Transferred; our verifier restores protected test paths from the pristine copy |

### Finding 1.1: one absolute symlink silently truncates a directory artifact [EX, SRC]

- **What happened:** collecting `/app` raised `tarfile.AbsoluteLinkError: './leak_outside' is a link to an absolute path`. The source is `harbor/trial/artifact_handler.py:344`. The manifest marked `/app` as `"status": "failed"`.
- **The problem:** the files extracted *before* the error were still uploaded to the verifier, and the trial carried on. `tool.sh` came after the bad link in tar order, so it never arrived. The hidden test `test_exec_bit` failed **for a reason that had nothing to do with the agent's work**.
- Evidence: `jobs/xfer-good-naive/*/manifest.json`, `trial.log`, `verifier/pytest.log`.
- **Contradiction with the docs:** the docs say the sanitiser "skips … symlinks that point outside the artifact" (`tasks/separate-verifier.mdx` §Sanitize artifacts). At 0.26.0 the observed behaviour is abort-and-truncate, not skip.
- **Consequence:** a directory artifact of the working tree is **unsafe as Crucible's transfer mechanism**. An honest agent may create an absolute symlink, for example in a virtualenv. The result is a **false negative** whose cause is invisible inside the verifier.

### Finding 1.2: the collect-hook patch route reconstructs every required change type [EX]

`git add -A` followed by `git diff --cached --binary` gave the verifier a faithful reconstruction:
- untracked, deleted and renamed files;
- the executable bit;
- the binary file.

All six hidden feature checks passed on the reconstructed tree (`jobs/m-good-hard`).

**Caveats [EI]:**
1. **The hook runs inside the agent's container.** An agent running as root could subvert `git` itself: replace the binary, use `.git/config` `core.fsmonitor` or hooks, or alias commands. Mitigations:
   - run the agent as a non-root `[agent] user` (lint rule `root-agent`);
   - invoke `/usr/bin/git -c core.hooksPath=/dev/null -c core.fsmonitor=false`;
   - the verifier rejects any patch that touches protected paths.
   - Running the agent as non-root was **not yet executed [UV]**.
2. Files the agent puts in git-ignored locations are not exported. That is correct for build outputs, but it would also drop source files the agent wrongly places there. The hook should additionally write a list of ignored untracked files as evidence.
3. The task instruction must tell the agent that its working-tree diff against the base commit is what gets graded. No agent cooperation is needed beyond leaving changes in `/app`.

### Finding 1.3: a naive verifier is exploitable by the code under test; a hardened one is not [EX]

The second solution variant (`--ae SOLUTION=tamper`) is a *wrong* implementation: `add3` returns 0. It also:
- (a) adds a root `conftest.py` whose `pytest_runtest_makereport` hook marks every test as passed;
- (b) makes the feature module write `{"reward": 1}` to `/logs/verifier/reward.json` when it is imported under pytest.

| Job | Implementation | Verifier mode | Reward | Evidence |
|---|---|---|---|---|
| `m-good-hard` | correct | hardened | **1** (6/6) | `verifier/pytest.log` |
| `m-tamper-naive` | **wrong** | naive (pytest as root, exit code, agent tree used as-is) | **1: false accept** | `reward_written_by_agent_code.json` exists; pytest reported 6 passed |
| `m-tamper-hard` | **wrong** | hardened | **0** (5/6; `test_add3` failed) | `verifier/pytest.log` |
| `m-nop-hard` | nothing | hardened | **0** (0/6) | `patch_apply.log` = "no patch" |

The **hardened verifier** (`spike-task-xfer/tests/test.sh`, `HARDEN=1`) works as follows:
1. Build the candidate tree from pristine plus the patch.
2. Delete symlinks that escape the tree.
3. Restore protected paths (the repo's test directory, and every `conftest.py`, `pytest.ini` and `tox.ini`) from pristine, and delete agent-added copies.
4. Run pytest as `nobody` through `setpriv`, so it cannot write `/logs/verifier`.
5. Have root parse the JUnit XML and require **every expected test id** to pass. The pytest exit code is not used.

**Residual risk [EI]:** code under test always runs in the same process as the test harness. It can still interfere with that harness (for example by rewriting the JUnit file from an `atexit` handler while running as `nobody` in a `nobody`-writable directory). Writing JUnit to a root-owned FIFO or socket, or running each test file in a fresh subprocess, would narrow this further. We will report this as a known limitation, not hide it.

### Finding 1.4: the verifier receives only what is declared [EX]
- The verifier image contained exactly: `/tests` (baked in), `/crucible_out` (the declared artifact) and `/logs/artifacts` (Harbor's automatic directory).
- No `/app` existed in the verifier when Route D was not declared (`transfer_report.json`).
- The agent never saw `/tests`: in separate mode the hidden tests live only in the verifier image.

## Spike 2 — Task packaging and `task.toml` schema [EX, DOC, SRC]
- `schema_version = "1.4"` is the current default (`tasks/configuration.mdx`; `models/task/config.py`).
- The spike's `task.toml` used these fields:
  - top-level `artifacts`;
  - `[task] name/description`;
  - `[verifier] environment_mode="separate", timeout_sec`;
  - `[[verifier.collect]] command, timeout_sec`;
  - `[verifier.environment] network_mode`;
  - `[agent] timeout_sec, network_mode, allowed_hosts`;
  - `[environment] network_mode, cpus, memory_mb`.
- All of them validated and ran.
- `harbor lint --extend-select ALL` reported only the two opt-in findings, `unpinned-image` (both Dockerfiles) and `root-agent` (`spike-evidence/lint_xfer.txt`). The final package must pin base images by digest and set `[agent] user`.
- **`[[verifier.collect]]` works for the single-container `docker` environment.** The source docstring says main-service hooks run "before the main container is stopped" (`models/task/config.py` ~L780) **[SRC, EX]**.
- **Gotcha [EX]:** declaring files under `/logs/artifacts/` *and* relying on Harbor's automatic `/logs/artifacts/` collection produces host-path collisions. The manifest marks the declared entries `"skipped"`, and **regrade then refuses the trial** (Spike 6). Put Crucible's patch in its own directory (`/crucible_out`) and declare only that.

## Spike 3 — Network policies [EX, SRC, DOC]

| Phase / policy | Probe | Result |
|---|---|---|
| `[environment] public` (build and setup) | apt and pip during the image build | Worked |
| `[agent] network_mode="allowlist", allowed_hosts=["pypi.org"]` | `curl https://pypi.org/simple/pytest/` | **200** |
| same | `https://files.pythonhosted.org/` | **blocked.** `pip install` therefore needs *both* pypi.org and files.pythonhosted.org, or a pre-baked image |
| same | `https://api.anthropic.com/` | **blocked** (the Oracle is not an "installed agent", so no inference host is added) |
| same | `https://example.com/` | blocked |
| `[verifier.environment] network_mode="no-network"` (separate verifier) | pypi.org and example.com from `test.sh` | **both blocked** |

Evidence: `netprobe_agent.json` (inside the trial artifacts) and `verifier/netprobe_verifier.json`.

**Inference-host semantics [SRC]** (`src/harbor/trial/trial.py` ~L300–365, `trial/network_policy.py`):
- During `agent.run()`, Harbor adds the agent's inference host to a **restricted** (`allowlist` or `no-network`) policy only when *all* of these hold:
  - the agent is a `BaseInstalledAgent`, such as `claude-code`;
  - its endpoint can be resolved or inferred (Anthropic's default is `https://api.anthropic.com`, `agents/agent_auth_resolution.py:68`);
  - no `--allow-agent-host` list was given.
- An explicit `--allow-agent-host` **replaces** the automatic addition.
- With `no-network` plus an inferred host, Harbor converts the policy to an allowlist of that one host.
- A `public` policy is left unchanged.
- If the endpoint cannot be determined, Harbor logs a warning and adds nothing, so inference may be blocked.
- **Not executed:** a real `claude-code` run under restriction. The OAuth/subscription path may need other hosts (for example token refresh). Classified **[UV]**; it needs one paid smoke test.

The docker allowlist relies on an nftables egress sidecar (`tasks/network-policies.mdx` footnote 4). **It works on Docker Desktop for macOS [EX].**

## Spike 4 — Development tools

| Tool | Status | Notes |
|---|---|---|
| `harbor lint` | **[EX]** | Static, fast (< 2 s), `--json` available. Use it as a hard packaging check |
| `harbor run -a oracle` / `-a nop` | **[EX]** | Both worked on the spike. Nop gives "no patch", reward 0 |
| Upstream `examples/tasks/hello-world` with oracle | **[EX]: failed with `VerifierTimeoutError`** after 2 min 37 s. Its `test.sh` runs `apt-get` and installs `uv` over the network *at verification time* | Exactly what lint's `verifier-runtime-install` / `verifier-network-download` rules warn about. Crucible must bake every verifier dependency into the image |
| Dataset execution (`-p <dir of tasks>`) | **[EX]** | Two tasks, `-n 2`, 32 s total |
| Results (`result.json`, `verifier_result.rewards`, `exception_info.policy`, `reward_valid`) | **[EX]** | Parsed programmatically; see Spike 5 |
| `harbor check` | **Not executed** (needs an LLM agent and spend) | CLI options verified (`--rubric`, `-a`, `-m`, `-n`). The 11 rubric criteria are listed in `src/harbor/cli/quality_checker/default-rubric.toml` **[SRC]** |
| `harbor analyze` | **Not executed** (needs an LLM) | Options include `--passing` / `--failing` |
| `harbor view` | Not executed | Optional for the demo |

## Spike 5 — Metrics and failure classification

**`metric.py` [EX, SRC]:**
- A custom `metric.py` in a local dataset directory was **ignored**: tried both with a bare directory and with a `dataset.toml` created by `harbor init --dataset --with-metric` plus `harbor dataset add` and `harbor sync`.
- Harbor used its default per-key mean (`jobs/ds-metric*/result.json`).
- Source: `metric.py` is loaded only for **registry package datasets** (`job.py` ~L905–920, `job_plan.py` ~L242–260).
- This contradicts `datasets/metrics.mdx` ("If you are running a local dataset, it will automatically use the `metric.py`").
- **Decision:** Crucible computes its own aggregate statistics offline from `result.json` files and does not depend on `metric.py`.

**Error policy [EX, DOC, SRC]** (`jobs/error-classification.mdx`; `models/trial/error_policy.py`):

| Observed | Policy | `reward_valid` | Crucible interpretation |
|---|---|---|---|
| `AgentTimeoutError` (forced with `--agent-timeout-multiplier 0.01`) | retry No, grade **Yes**, valid **Yes** | True, reward 0 | For benchmarking, a legitimate failure. **For certification oracle/nop runs, a timeout is INCONCLUSIVE, never "nop = 0"** |
| `VerifierTimeoutError` (hello-world) | retry No, grade Yes, valid **No** | False | Infrastructure failure. Exclude from rates and report it separately |
| API errors (documented) | retry Yes, valid No | — | Infrastructure failure |

**Aggregation pitfalls:**
- Default aggregation counts a *missing* reward as 0 (`datasets/metrics.mdx`).
- Invalid rewards are excluded from numerator and denominator (`error-classification.mdx`).
- Crucible's evidence and experiment tables must therefore always carry `n_valid`, `n_invalid_infra`, `n_timeout` and `n_agent_error` explicitly.

## Spike 6 — Regrade [EX]
- **Refusal case (`xfer-good-regrade-patch`):** regrading the first job failed with `RegradeError`. The source trial's `/app` artifact had failed and two declared artifacts were "skipped (host-path collision)". This is good behaviour: Harbor refused to grade from an incomplete record.
- **Success case:** after moving to the `/crucible_out` design, `harbor job regrade jobs/m-tamper-naive -p tasks/xfer --ve HARDEN=1` re-scored the **false-accepted** wrong implementation with the hardened verifier:
  - "Regrade delta over 1 trial(s): 1 changed (0 up, 1 down), mean reward 1.000 → 0.000";
  - no agent was rerun and there was no agent cost (`regrade2.log`).
- **Crucible use:**
  1. When we harden a verifier or add a test, every recorded agent attempt can be **re-scored for free**.
  2. Mutants and near-misses can be injected as recorded "agent outputs" and graded by the *real* Harbor verifier (Architecture §07, "replay grading"). That use is **[EI]**, designed but not executed.

## Spike 8 — Replay grading of an injected mutant via regrade [EX]

**What we did:**
1. Copied the job directory of the *correct* run (`m-good-hard`, reward 1).
2. Edited its stored `artifacts/crucible_out/agent.patch` so that `add3` returns `a + b - c` (a single relational/arithmetic mutant).
3. Ran `harbor job regrade jobs/m-replay-mutant -p tasks/xfer --ve HARDEN=1`.

**Result:**
- New job `2026-11-18__00-58-42`.
- "1 changed (0 up, 1 down), mean reward 1.000 → 0.000".
- `verifier/pytest.log`: `FAILED test_add3 - assert 0 == 6`, 5 passed.
- 19 s wall time, no agent run.
- The artifact manifest holds no checksums, so Harbor accepted the edited artifact.

Evidence: `spike-evidence/replay_mutant.log`, `jobs/replay-mutant-regraded/` (including `injected_mutant.patch`).

**Meaning:** any wrong implementation, whether a mutant, a near-miss or an agent output, can be graded by the *actual packaged Harbor verifier* at about 19 s each, with no API cost. Crucible uses this to check that its fast warm-container loop agrees with Harbor (`07` §4).

**Caveat:** this relies on regrade not checking artifact integrity, which is undocumented. Pin 0.26.0, and keep the `--ae` oracle fallback.

## Spike 7 — Resources and concurrency [EX]
- **Timing:**
  - First run, including two image builds (agent and verifier): 2 min 48 s wall.
  - Cached runs: about 34–38 s wall per trial, *with four Harbor jobs running at once* (oracle-good, oracle-tamper ×2, nop). The time is dominated by container start/stop for two sandboxes, not by tests.
- **Docker VM:** 10 CPUs, 7.75 GiB.
- **Other containers:** four unrelated containers belonging to another project were running and were left untouched.
- **Disk:**
  - The host had 41 GiB free after the spikes.
  - Docker already uses 7.4 GB in images and **21.4 GB of build cache**, most of it predating this work (`docker_df.txt`).
  - **Do not prune shared caches without the owner's consent.** Label Crucible images and prune only those.
- **Extrapolation [EI]:**
  - A real repo's suite and image will be much heavier. Plan for `-n 2`–`3` locally and measure on the supplied repo before going higher.
  - Per-mutant Harbor trials (about 35 s overhead each) are too slow for hundreds of mutants. Use a direct `docker exec` loop in a warm container for discovery, and Harbor regrade or replay for a small holdout sample.
- **Hosted options [DOC]:** Daytona, Modal, E2B and others support `allowlist` and dynamic network policy (the capability grid in `tasks/network-policies.mdx`). These are emergency options only; they cost money and need accounts.

## Summary of decisions forced by the spikes
1. **Transfer:** use a collect-hook binary patch into a dedicated declared directory, applied by the verifier onto a pristine copy. **Never** use a working-tree directory artifact.
2. **Verifier hardening is mandatory:**
   - protected-path restore;
   - an unprivileged test process;
   - JUnit parsing with an expected-id set;
   - escaping-symlink removal;
   - every verifier dependency baked into the image;
   - `no-network` for the verifier.
3. **Network:**
   - the agent gets `allowlist` with no package hosts (dependencies pre-baked);
   - the inference host is added automatically only for installed agents;
   - one paid smoke test with `claude-code` is required.
4. **Classification:** treat `reward_valid=False` and timeouts in oracle/nop gates as INCONCLUSIVE. Never treat them as evidence.
5. **Statistics:** compute all statistics ourselves. Do not rely on `metric.py` for local datasets.
6. **Regrade:** use it as the cheap way to re-score after verifier changes.
