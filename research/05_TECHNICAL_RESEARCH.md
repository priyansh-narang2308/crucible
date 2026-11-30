# 05 — Technical Research

Labels follow 01: [VF] verified fact, [RC] research-based conclusion, [EI] engineering inference, [UA] unverified assumption. Every URL is listed in `11_SOURCE_REGISTER.md`.

---

## Part A — Harbor framework deep dive (Track 1 task interface)

### A.1 How we researched it
- We cloned `github.com/harbor-framework/harbor` shallowly at commit `11980e05e7809fd4b19610d81b9b2c170829edbc` (17 Nov 2026) into a scratch area. We **read** the source and the bundled Mintlify docs. We did not execute anything. **[VF]**
- We fetched the public docs (`docs.harborframework.com/llms.txt` and its task, verifier, lint and run-a-job pages), the homepage, the README, `pyproject.toml` and the releases page. **[VF]**

### A.2 Identity, version, requirements [VF]
- Harbor is "a framework from the creators of Terminal-Bench for evaluating and optimizing agents and language models". It is the "official harness for Terminal-Bench-2.0". (README)
- The latest release is **v0.26.0** (13 Nov). `pyproject.toml` declares `requires-python = ">=3.12"`, Apache-2.0, entry point `harbor = "harbor.cli.main:app"`. Install with `uv tool install harbor` or `pip install harbor`.
- The default sandbox ("environment") is **docker**. Others include podman, apple-container, daytona, modal, e2b and about 30 more.
- Built-in agents include `oracle`, `nop`, `claude-code`, `codex`, `gemini-cli`, `openhands`, `mini-swe-agent`, `swe-agent`, `terminus-2`, `aider` and about 40 others.
- The `claude-code` agent accepts `ANTHROPIC_API_KEY` / `ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_BASE_URL`. It also supports a subscription OAuth token via `CLAUDE_CODE_OAUTH_TOKEN` together with `CLAUDE_FORCE_OAUTH`. (source `src/harbor/agents/installed/claude_code.py` lines ~143–163)
- **[EI]** This matters: if the organisers give us Claude Code *subscriptions* rather than raw API keys, Harbor can still drive Claude Code through the OAuth token path.

### A.3 Task package anatomy [VF] (docs `tasks/overview`, `tasks/configuration`, tutorial `create-a-task`)
```
my-task/
├── instruction.md          # markdown handed to the agent (not placed in the env as a file)
├── task.toml               # config + metadata (schema_version = "1.4")
├── environment/Dockerfile  # agent sandbox (or docker-compose.yaml)
├── solution/solve.sh       # reference solution, run only by the Oracle agent
└── tests/
    ├── Dockerfile          # (separate-verifier mode) verifier image, tests baked in
    ├── test.sh             # entry point; must write /logs/verifier/reward.txt|reward.json
    └── test_*.py
```
- **Reward:** `/logs/verifier/reward.txt` holds a single number. `/logs/verifier/reward.json` holds a dict of named numeric metrics, and if both files exist the JSON wins. **Multi-metric rewards are therefore native.** Harbor **deletes** stale reward files before verification starts.
- **`task.toml` fields we will use:** `[task] name/authors/description/keywords`; `[metadata]` (free-form, which is where our provenance goes); `[verifier] timeout_sec, environment_mode = "separate", network_mode`; `[agent] timeout_sec, user, network_mode`; `[environment] docker_image, cpus, memory_mb, storage_mb, network_mode, workdir`; top-level `artifacts` and top-level `source` (a provenance string).
- **Separate verifier** (the default for `harbor task init` since the recent breaking change): the verifier runs in a **fresh** container, and only declared `artifacts` cross over from the agent sandbox. Those artifacts are sanitised: symlinks pointing outside are dropped, setuid bits are cleared, and FIFOs and devices are skipped. Image precedence is `[verifier.environment].docker_image` > `tests/Dockerfile` > `[environment].docker_image` > `environment/Dockerfile`. Dedicated verifier images must bake in `/tests/test.sh`.
  - **[EI] Consequence for code tasks:** the agent's work product is the modified repository. Two designs work:
    - (a) Declare the repo working tree as an artifact. The verifier image holds the *pristine base repo plus hidden tests*, and the artifacts are overlaid at their source paths.
    - (b) Use shared mode and accept a weaker isolation boundary.
  - Design (a) is the correct, modern one. It is also exactly the "separate verifier" path that Harbor now pushes by default. A better variant has the agent's change **exported as a diff artifact** (`git diff` produced by a post-agent artifact step) and applied by the verifier onto a pristine checkout. Then any tampering with test infrastructure in the agent sandbox is irrelevant. **[UA] Needs a spike** to confirm the artifact path semantics for a whole directory, and the size limits.
- **Oracle agent:** copies `solution/` to `/solution` and runs `solve.sh` from the task workdir. Without `solution/`, Oracle cannot run. **Multiple solutions** are supported by convention: pass `--ae SOLUTION=2` and branch inside `solve.sh`. **Nop agent:** literally does nothing (`run()` is `pass`). We read the source.
  - **[RC]** The two give the canonical validity pair: **Oracle ⇒ reward 1** (solvable) and **Nop ⇒ reward 0** (tests are not vacuous). The Harbor team frames multiple reference solutions as protection against verifier overfitting.
- **Multi-step tasks:** `[[steps]]` with `steps/<name>/{instruction.md, tests/, solution/, workdir/}`, `min_reward` early-stopping gates, and a `multi_step_reward_strategy` of `mean` or `final`. Filesystem state persists between steps.
- **Instruction guidance:** use concise, outcome-focused instructions; give absolute paths and **define output schemas so instructions and tests agree**; put canary GUIDs in leading markdown comments, which are stripped automatically.
- **Git-pinned datasets:** `registry.json` entries have `git_url` and `git_commit_id`. The docs recommend "pin remote tasks to full commit SHAs for reproducible runs". You can run straight from a repo with `harbor run --repo org/repo@<sha>`.

### A.4 Built-in quality tooling [VF] (docs `tasks/lint`, news `reward-hacking` dated 28 Oct 2026, source `cli/quality_checker/default-rubric.toml`)

| Tool | What it does | Our use |
|---|---|---|
| `harbor lint <task>` (static, no sandbox) | Rules: `invalid-task-config`, `unknown-config-field`, `invalid-task-files`, `shared-verifier`, `agent-image-test-leak`, `unpinned-python-dependency`, `verifier-runtime-install`, `verifier-network-download`, artifact overlap; opt-in `root-agent`, `unpinned-image`; compose privilege and mount checks | Gate G0. Run with `--extend-select ALL` and store the `--json` output |
| `harbor check <task> [--rubric]` | An agent grades the task source against an **11-criterion rubric**: behavior_in_task_description, behavior_in_tests, informative_test_structure, anti_cheating_measures, structured_data_schema, pinned_dependencies, typos, tests_or_solution_in_image, test_deps_in_image, hardcoded_solution, file_reference_mentioned | Gate G7 (spec/test alignment). An LLM judge, so its result is **advisory**, and we label it that way |
| `harbor analyze <job>` | An agent classifies each trial on two axes: **reward hacking** and **task specification** (was the failure the agent's fault?) | Post-benchmark triage of agent failures |
| `harbor view <jobs>` | A local web viewer for trajectories, rewards, cost and timing | Live demo and judge inspection |
| `.harborignore` | Keeps dev files such as verifier unit tests in version control while keeping them **out of the sandbox** | We keep the mutation and near-miss evidence next to each task without leaking it |
| Semantic task versioning plus `harbor run --diff` | patch = reuse trials, minor = regrade, major = rerun | Lets us evolve tasks without paying for a full rerun |

**[RC] Key insight.** The Harbor team says plainly that **lint "does not guarantee task or verifier correctness"**, and `check` and `analyze` are LLM judges. **Harbor provides no executable proof that tests catch wrong behaviour.** That is the gap the hackathon rubric targets ("Show tests catch missing or incorrect behaviour"), and it is the gap our concept fills (see 04).

### A.5 How existing feature-task benchmarks are packaged in Harbor [VF] (adapters read from source)

| Adapter | Construction method | Reference solution | Test oracle |
|---|---|---|---|
| **FeatureBench** (ICLR 2026, arXiv 2602.10975) | **Feature ablation**: `setup_patch` scrambles or removes an existing feature; `test_patch` removes its tests | Reverse of the setup patch | Existing repo tests: FAIL_TO_PASS + PASS_TO_PASS; binary reward plus `pass_rate` |
| **FeatBench** (arXiv 2509.22237) | Mined from real releases and PRs | The upstream PR | F2P + P2P pytest selections |
| **SWE-smith** (arXiv 2504.21798) | **Bug injection** into working repos, keeping the instances that break existing tests | The inverse patch | Existing tests that break |
| **SWE-bench family** | Real issues and PRs | The upstream patch | F2P + P2P |

**[RC] Lessons:**
1. Every serious benchmark uses the **F2P + P2P** pattern: new-behaviour tests must go from failing to passing, and regression tests must keep passing. The hackathon's "feature tests + regression checks" is the same thing.
2. None of these methods creates *new* features. They **recover** removed features, mine historical ones, or inject bugs. The hackathon explicitly asks for *new feature-development tasks* on a supplied repo, which may have no useful history.
3. FeatureBench results show that feature tasks are much harder than bug fixes. Its best reported model, Claude Opus 4.5, resolves **11.0%**. The tasks average **790 LoC across 15.7 files**. **[VF from search summary of arXiv HTML]** Our tasks have to be *smaller* (5–150 LoC) so that a 17-day build can certify them and agents can actually discriminate on them.

---

## Part B — Track 1 landscape: task synthesis, test adequacy, benchmark reliability

| Work | What it shows | Relevance |
|---|---|---|
| **SWE-bench Verified** (OpenAI) | 93 professional developers screened the issues for underspecification and inadequate tests and kept 500 samples | Validity normally needs expensive human review → **automated validity evidence is valuable** [RC] |
| **UTBoost** (ACL 2025, arXiv 2506.09289) | **26/500 (5.2%)** of SWE-bench Verified instances have insufficient tests. Augmented tests flag **92 of 584** previously "passing" patches as wrong. Leaderboard rankings changed for 24.4% of entries | **Weak tests are the main failure of coding benchmarks**, even after expert review [VF] |
| **Terminal-Bench** (arXiv 2601.11868) | 89 tasks, each reviewed manually by 3 people (about 3 h per task according to a secondary source). An adversarial agent tried to cheat on each task. A follow-up paper ("Benchmarks as Software", arXiv 2611.08417) reportedly found issues in about 30% of tasks → TB 2.1 | Quality takes **hours of human review per task**. Automated certification can replace part of that [RC]. The 30% figure is unverified |
| **SWE-smith** (NeurIPS 2025 D&B) | 50k instances from 128 repos, automatically, by breaking tests | Scale through *execution-validated* synthesis [VF] |
| **R2E-Gym** (NeurIPS 2025) | SWE-GEN: procedural environments from commits, plus hybrid (execution + LLM) verifiers; 8,135 tasks | "Hybrid verification" is an accepted idea [VF] |
| **MutGen** (arXiv 2506.02954) | LLM tests on one HumanEval-Java subject reached **100% line and branch coverage but only a 4% mutation score**. Mutation feedback in the prompt improves the kill rate | **Coverage is not adequacy; mutation score is the stronger measure.** Mutation feedback can repair tests [VF] |
| **LLM mutants** (FSE 2025, arXiv 2406.09843) | LLM mutants detect more faults (93% vs 74%) but compile less often and include more equivalent mutants than rule-based ones | Use **both** rule-based and LLM "near-miss" mutants, and filter equivalents [VF] |
| **N-Version Programming with Coding Agents** (arXiv 2606.20158) | Divergence between independently generated implementations often signals **spec ambiguity**. Correlated faults exist | Use N-version disagreement as an **ambiguity detector**. Agreement does **not** prove correctness, which is a stated limitation [VF from search summary] |

**[RC] Gap in the literature that we exploit.** Existing pipelines use one of two validation methods: execution validation, which tells you the tests *can* pass and *do* fail at baseline, or LLM-judge review. As far as we found, **no public task-synthesis pipeline gives each new-feature task a requirement-level adequacy certificate**: per requirement clause, a measured proof that a violation of that clause is caught. We do not claim this is unprecedented in industry. We claim it is not standard practice in the benchmarks we reviewed. **[EI]**

---

## Part C — Track 2 landscape: synthetic visual evaluation

| Work | Key finding | Implication |
|---|---|---|
| **BlindTest: "VLMs are blind"** (arXiv 2407.06581) | Seven trivial geometric tasks (circle overlap, line intersections, counting nested squares). Frontier VLMs fail many of them, and "slow-thinking" VLMs are no better | Low-level perception is a real weakness, and programmatic generation exposes it cheaply [VF] |
| **BLINK** (arXiv 2404.12390) | 14 classic CV tasks, 3,807 multiple-choice questions; models "see but do not perceive" | Perception-heavy tasks separate models [VF summary] |
| **MMStar** (arXiv 2403.20330) | Many benchmark items are answerable **without the image**. GeminiPro scores 42.9% on MMMU with no image. Introduces *multi-modal gain* and *leakage* metrics | **A blind (text-only) baseline is mandatory** in any serious visual benchmark [VF] |
| **CharXiv** (NeurIPS 2024) | Real arXiv charts. GPT-4o reaches 47.1% on reasoning questions vs 80.5% for humans. Small changes to the chart or question drop scores by up to 34.5% | Template charts overstate ability; robustness to perturbation is a finding [VF] |
| **SPHINX** (arXiv 2511.20814) | A synthetic gym of 25 puzzle types with verifiable answers; GPT-5 about 51% | Procedural, verifiable visual puzzles are **already an active research area**, so novelty has to come from the domain and the method [VF] |
| **TACIT** (arXiv 2603.00206) | Programmatic benchmark: 10 tasks, near-miss distractors, CV-verified generative track | Near-miss distractors are known practice [VF summary] |
| **MechVQA** (2605.30794), **AECV-Bench** (2601.04819), **DrawingVQA** (2607.15418) | Engineering and architectural drawings: OCR is strong, while spatial and multi-view reasoning and symbol counting (doors and windows) are weak | **Practically important failure areas** with clear real-world stakes [VF summaries] |
| **Circuit VQA**: Circuit-MLLM (2609.15668), AMSbench (2505.24138), ElectroVizQA (2412.00102) | Circuit-schematic VQA benchmarks already exist, some built synthetically | A circuit-schematic Track 2 concept is **not** novel by domain alone [VF summaries] |

**[RC] Track 2 conclusions:**
1. Ground truth from programmatic rendering is easy and is **already shown in the organiser's own example**. Teams will get validity "for free", so it will not differentiate anyone.
2. The real differentiators in Track 2 are: (a) **evidence sufficiency** (proving the pixels carry the answer), (b) **blind baselines and minimal-pair counterfactuals** (proving the image is necessary and that the model is *reading* it), (c) domain impact, and (d) the quality of findings. All of these are known techniques (MMStar, CharXiv, TACIT). A strong Track 2 entry would be *well-executed known science*, not new territory.
3. Track 2 findings depend on **which VLMs we can call and how often**. This is unknown (U-3, U-4).

---

## Part D — Local environment check [VF] (run on 17 Nov 2026)

| Resource | Value | Implication |
|---|---|---|
| Machine | Apple M4, 10 cores, 16 GB RAM, macOS 27.2.1 | Fine for Docker on CPU; no CUDA (none needed) |
| Free disk | **43 GiB free of 460 GiB (91% used)** | **Constraint.** Budget about 15 GB for Docker images. Prune aggressively. Avoid local model downloads |
| Python | 3.13.9 (anaconda) and `uv` 0.8.19 | Harbor needs ≥ 3.12 ✓. Use a `uv`-managed project venv, not anaconda base |
| Docker | Docker Desktop 29.9.3 installed, **daemon not running** | Must start Docker Desktop before any Harbor run |
| Git | Present. Workspace is **not** a git repo | Run `git init` when implementation starts |
| Node | Present (`/opt/homebrew/bin/node`) | Usable if the supplied repo is JS/TS |
| Workspace | Only `Template.pptx` and `.DS_Store` | No existing code to protect |

**[EI] Resource conclusion:**
- Track 1 needs Docker images for the supplied repo. Every task shares **one base image** pinned to the starting commit, so disk use is O(1 image) plus small per-task layers.
- Mutation runs execute in containers. Assuming a test suite under 2 minutes, about 20 mutants × 15 tasks ≈ 300 test runs ≈ 2–10 CPU-hours. That is feasible overnight, and parallelisable to 4–6 concurrent containers on 10 cores and 16 GB.
- Track 2 needs no Docker and only small CPU rendering.

---

## Part E — Model and pricing facts for cost planning [VF]
From Anthropic's API reference (list prices cached 3 Nov 2026), in USD per 1M tokens, input/output:
- Claude Opus 5.5 (`claude-opus-5-5`): $4 / $20
- Claude Sonnet 5.5 (`claude-sonnet-5-5`): $2 / $10
- Claude Haiku 5.5 (`claude-haiku-5-5`): $0.10 / $0.50
- The Message Batches API runs asynchronously at 50% of the cost.

**[UA]** The organiser's access may be capped, may cover particular models only, or may go through a proxy. Re-plan when U-3 and U-4 are known.
