# Crucible

**A coding-task factory that tests its own tests.**

Crucible turns an existing repository into Harbor-ready feature-development tasks. Before any AI coding agent is evaluated on a task, Crucible attacks the task's hidden tests with deliberately wrong implementations, and ships the task only if the tests catch every one.

[![CI](https://github.com/priyansh-narang2308/crucible/actions/workflows/ci.yml/badge.svg)](https://github.com/priyansh-narang2308/crucible/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12-3E6B4C.svg)](https://www.python.org/downloads/release/python-3120/)
[![Harbor](https://img.shields.io/badge/Harbor-0.25.x-3E6B4C)](https://www.harborframework.com/)
[![Live prototype](https://img.shields.io/badge/live%20prototype-Hugging%20Face-3E6B4C)](https://priyansh2308-crucible.static.hf.space)

Innodata Frontier AI Hackathon 2026 · Track 1: Coding Task Factory · Team **The Blacklisted**

| | |
|---|---|
| Live prototype | [priyansh2308-crucible.static.hf.space](https://priyansh2308-crucible.static.hf.space). Open **Live Lab** to run the hidden tests in your browser. |
| Demo video | [youtu.be/-V3OrllN480](https://youtu.be/-V3OrllN480) |
| Target repository | [`pallets/click`](https://github.com/pallets/click) 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` |
| Sample tasks | 5 Harbor task packages in [`evidence/phase-f/click/`](evidence/phase-f/click/) |
| Presentation | [`presentation/Crucible.pptx`](presentation/Crucible.pptx) |
| Documentation | [`docs/`](docs/) |

## Contents

1. [The problem](#the-problem)
2. [Architecture](#architecture)
3. [How the hidden tests are attacked](#how-the-hidden-tests-are-attacked)
4. [Harbor task package](#harbor-task-package)
5. [Certification](#certification)
6. [Results on pallets/click](#results-on-palletsclick-851)
7. [Live prototype](#live-prototype)
8. [Quickstart](#quickstart)
9. [CLI](#cli)
10. [Repository layout](#repository-layout)
11. [Scope and limitations](#scope-and-limitations)

---

## The problem

A benchmark task is only as good as its hidden tests. If the tests miss a requirement, an incorrect implementation still passes and the benchmark rewards broken code. This is most likely when the same process writes both the reference solution and the tests, because the tests inherit the solution's blind spots.

Crucible treats the tests as the thing under test. It builds the reference solution and the tests independently from a written contract, then tries to break the tests before anyone relies on them.

## Architecture

<p align="center">
  <img src="docs/images/architecture.svg" alt="Crucible architecture: a pinned repository flows through repository intelligence, independent construction, adversarial validation, and Harbor packaging with certification. All runs are hashed into an evidence store." width="100%">
</p>

The pipeline has four stages. Each stage writes its output to disk with a SHA-256 hash, so every number in this README can be traced back to a recorded run.

| Stage | What happens | Module(s) in `src/crucible/` |
|---|---|---|
| 1. Repository intelligence | Check compatibility, run the existing test suite three times in Docker to find flaky tests, and propose features cited to the source. A human approves which features become tasks. | `intake.py`, `profile.py`, `intel.py`, `discover.py` |
| 2. Independent construction | Write a contract of numbered requirements. A reference builder and a test builder each work from the contract alone and never see each other's output. | `contract.py`, `specfactory.py`, `roles.py` |
| 3. Adversarial validation | Attack the tests with wrong twins, code mutants and regression guards, and record which test caught each failure. | `twingen.py`, `mutate.py`, `attribution.py`, `holdout.py`, `repair.py` |
| 4. Harbor and certification | Package the task for Harbor, run the oracle and nop agents, and issue a certificate that lists any open risk. | `package.py`, `harborx/`, `verifier/`, `certify.py`, `policy.py`, `review.py` |

Supporting pieces: `llm.py` is the model runtime (offline replay, local Ollama, or a hosted provider, always behind a budget ledger), and `server.py` with `templates/` is the Workbench web console.

## How the hidden tests are attacked

<p align="center">
  <img src="docs/images/validation-workflow.svg" alt="Five kinds of candidate run against the same hidden tests: the reference must pass, the unchanged repository must fail, every wrong twin must fail on the right test, mutants must be killed, and the existing suite must still pass." width="100%">
</p>

- **Wrong twins** are near-miss implementations, each written to break exactly one contract requirement. Every hidden test name carries its requirement (`test_r3_...`), so Crucible can check not only that a twin was caught but that it was caught by the test for the requirement it broke.
- **Mutation testing** applies automated edits to the reference solution. A surviving mutant points to behaviour no test pins down.
- **Regression guards** are the repository's own tests. The reference patch must leave all of them passing.

If any twin survives, the requirement it broke has no real test, and the task goes back for repair instead of shipping.

## Harbor task package

<p align="center">
  <img src="docs/images/task-package.svg" alt="A Harbor task directory containing the instruction, task.toml, Dockerfile, reference solution and hidden tests. Harbor runs the oracle, nop and evaluated agents against it." width="100%">
</p>

Every task is a self-contained [Harbor](https://www.harborframework.com/) directory. The oracle agent applies the reference patch and must score 1.0. The nop agent changes nothing and must score 0.0. Only then is the task used to grade a real coding agent.

## Certification

<p align="center">
  <img src="docs/images/certification.svg" alt="Eight certification gates feed a decision rule where the weakest result wins, producing certified, provisional or not certified." width="100%">
</p>

A task is certified only when all eight gates pass. A weak gate makes the task provisional, and its reason is written into the certificate rather than hidden. The policy itself (`certification.toml`) is bound to its content hash and must be approved by a team member.

## Results on pallets/click 8.5.1

| Task | Harbor task ID | Feature | Files changed | Feature tests | Wrong twins |
|---|---|---|---|:---:|:---:|
| M1 | `click-response-files` | Response files (`@args.txt` expands to arguments) | `core.py` | 22 | 11 |
| M2 | `click-duration-type` | `Duration` parameter type | `types.py`, `__init__.py` | 23 | 11 |
| M3 | `click-choice-prefix` | Opt-in unique-prefix matching for `Choice` | `types.py` | 18 | 11 |
| M4 | `click-option-conflicts` | Mutually exclusive options (`conflicts_with`) | `core.py`, `types.py` | 19 | 11 |
| M6 | `click-sensitive-options` | Sensitive options that never show their value | `core.py` | 15 | 11 |

Across all five tasks:

| Check | Result |
|---|---|
| Existing Click tests used as regression guards | 2,434, stable over 3 Docker census runs, 0 flaky |
| Wrong twins | 55 tested, **0 survived** (45 caught by the targeted requirement, 10 by others) |
| Code mutants | **110 of 111 killed**. The survivor changes error-message wording the contract leaves unspecified. |
| Harbor 0.25.0 oracle agent | 1.0 on every task |
| Harbor 0.25.0 nop agent | 0.0 on every task |
| Cross-task independence | Each task's reference scores 0.0 on every other task's tests |
| Paid model API spend | $0 |

Source data: [`evidence/baseline_comparison.json`](evidence/baseline_comparison.json) and [`evidence/phase-f/click/`](evidence/phase-f/click/).

## Live prototype

<p align="center">
  <img src="docs/images/live-prototype.svg" alt="The static site is built from the repository, hosted on a Hugging Face static Space, and runs Python and pytest inside the visitor's browser through Pyodide." width="100%">
</p>

The [live prototype](https://priyansh2308-crucible.static.hf.space) is the Workbench built as a static site. Its **Live Lab** loads Python and pytest into your browser, assembles Click at the pinned commit, applies the implementation you pick (the reference, the unchanged repository, or any wrong twin) and runs that task's hidden tests on the spot. **Run all 13** repeats this for every implementation of a task in a few seconds.

| Page | What it shows |
|---|---|
| Overview | The method, the headline numbers and the five tasks |
| Live Lab | Run the hidden tests against any implementation, in the browser |
| Tasks | Requirements, tests and twins for each task |
| Evidence | Cross-task check, agent runs, cost, and how to verify the hashes |
| Certificate | Every gate with its result and reason |

## Quickstart

**Requirements:** Python 3.12 and [uv](https://docs.astral.sh/uv/). Docker and Harbor 0.25.x are needed only for container and Harbor runs.

```bash
git clone https://github.com/priyansh-narang2308/crucible.git
cd crucible
uv sync
```

Run the deterministic test suite (no Docker or network needed):

```bash
uv run pytest -m "not docker and not harbor"
```

Start the Workbench at `http://localhost:8000`:

```bash
uv run crucible serve --port 8000
```

Build the static site, exactly as deployed to the live prototype:

```bash
uv run python scripts/build_static.py site/
```

Run the Workbench as a container, with the Live Lab running on the server:

```bash
docker build -t crucible-workbench . && docker run -p 7860:7860 crucible-workbench
```

Run a packaged task on Harbor:

```bash
harbor run -p evidence/phase-f/click/M3/task -a oracle
```

Verify the preserved evidence:

```bash
shasum -c evidence/phase-e/PRESERVED_EVIDENCE.sha256
```

Regenerate the diagrams in this README:

```bash
python scripts/make_diagrams.py
```

## CLI

| Command | Purpose |
|---|---|
| `crucible intake` | Read-only compatibility check of a repository |
| `crucible profile` | Code inventory and baseline test census |
| `crucible generate` | Model-driven task generation within a budget |
| `crucible package` | Assemble a Harbor task from a contract and reference |
| `crucible certify` | Run wrong twins and mutants against the hidden tests |
| `crucible harbor-check` | Run the oracle, nop and regrade gates on Harbor |
| `crucible review` | Record a human review or approval |
| `crucible policy-approve` | Bind a certification policy to its content hash |
| `crucible report` | Build a report across task certificates |
| `crucible serve` | Launch the Workbench |

Run `crucible <command> --help` for options.

## Repository layout

```
src/crucible/   engine, CLI, model runtime and Workbench
scripts/        static-site build and diagram generation
tests/          unit, engine, policy and UI tests
factory/        contracts, twins and reference files for the Click tasks
evidence/       hashed run evidence (phases B to F)
docs/           architecture, Harbor specification, phase reports, images
fixtures/       synthetic projects and recorded model replays
presentation/   submission deck
```

## Scope and limitations

- **How the Click tasks were built.** The contracts, reference solutions and tests for the five Click tasks were written by hand under the same isolation rules the pipeline enforces. The automated builders (`crucible generate`) are demonstrated end to end on fixture projects, with recorded model replay.
- **No task is fully certified yet.** Certificates are provisional because risk R-A is open: regression results are observed inside the candidate's own container, so a hostile patch could in principle interfere with them. Full certification needs an independent verifier container. That works on Harbor 0.26 fixtures, but is not yet in place for the Click tasks.
- **Models and cost.** All recorded runs use offline replay or a local model (`gemma4:e2b` through Ollama). Paid model API spend was $0.

## Team

**The Blacklisted** · Team leader: Priyansh Narang
