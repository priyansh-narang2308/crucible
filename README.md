# Crucible

**A coding-task factory that tests its own tests.**

Crucible turns an existing repository into Harbor-ready feature-development tasks, then challenges each task's hidden tests with deliberately wrong implementations before any AI coding agent is evaluated on it.

[![CI](https://github.com/priyansh-narang2308/crucible/actions/workflows/ci.yml/badge.svg)](https://github.com/priyansh-narang2308/crucible/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/release/python-3120/)
[![Harbor](https://img.shields.io/badge/Harbor-0.25.x-blue)](https://www.harborframework.com/)

Innodata Frontier AI Hackathon 2026 · Track 1: Coding Task Factory · Team **The Blacklisted**

| | |
|---|---|
| Target repository | [`pallets/click`](https://github.com/pallets/click) 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` |
| Sample tasks | 5 Harbor task packages in [`evidence/phase-f/click/`](evidence/phase-f/click/) |
| **Live prototype** | [huggingface.co/spaces/priyansh2308/crucible](https://huggingface.co/spaces/priyansh2308/crucible): open **Live Lab** to run the hidden tests in your browser |
| Demo video | [youtu.be/-V3OrllN480](https://youtu.be/-V3OrllN480) (4:05) |
| Presentation | [`presentation/Crucible.pptx`](presentation/Crucible.pptx) |
| Documentation | [`docs/`](docs/) |

---

## The problem

A benchmark task is only as good as its hidden tests. If the tests miss a requirement, an incorrect implementation still passes, and the benchmark rewards broken code. This is most likely when the same process writes both the reference solution and the tests, because the tests inherit the solution's blind spots.

## The approach

Crucible builds the reference solution and the hidden tests independently from a written contract. It then attacks the tests:

- **Wrong twins:** near-miss implementations that each break exactly one contract requirement. A task's tests must fail every twin, and the failure must point to the requirement that was broken.
- **Mutation testing:** automated code mutants of the reference solution, which the tests must also reject.
- **Regression guards:** the repository's existing test suite, which must still pass.

Only a task that survives all of this is packaged for Harbor and given a quality certificate. The certificate lists any remaining risk instead of hiding it.

## Architecture

```mermaid
flowchart TD
    R[Target repository<br/>pinned commit] --> I

    subgraph S1[1 · Repository intelligence]
        I[Intake & compatibility] --> P[Profile & Docker test census<br/>3 runs, flaky detection]
        P --> D[Feature discovery<br/>cited candidates]
        D --> H{Human approval}
    end

    H --> C[Contract<br/>numbered requirements]

    subgraph S2[2 · Independent construction]
        C --> RB[Reference builder]
        C --> TB[Test builder]
        RB -.isolated.- TB
    end

    RB --> G
    TB --> G

    subgraph S3[3 · Adversarial validation]
        G[Hidden tests + regression guards] --> W[Wrong twins<br/>one requirement broken each]
        G --> M[Mutation testing]
        W --> A[Per-requirement attribution]
        M --> A
    end

    A --> K[Harbor task package<br/>instruction · solution · tests · Dockerfile · task.toml]

    subgraph S4[4 · Harbor execution]
        K --> O[Oracle agent: must score 1.0]
        K --> N[Nop agent: must score 0.0]
        K --> AG[Evaluated agents]
    end

    O --> Q[Quality certificate<br/>18 gates · residual risks]
    N --> Q
    AG --> Q
    Q --> E[(Hashed evidence)]
```

| Stage | Module(s) in `src/crucible/` | Output |
|---|---|---|
| Repository intelligence | `intake.py`, `profile.py`, `intel.py`, `discover.py` | Compatibility report, test census, cited feature candidates |
| Contract and construction | `contract.py`, `specfactory.py`, `roles.py` | Contract, reference patch, hidden tests |
| Adversarial validation | `twingen.py`, `mutate.py`, `attribution.py`, `holdout.py`, `repair.py` | Twin and mutant results, requirement attribution |
| Packaging and Harbor | `package.py`, `harborx/`, `verifier/`, `agents/` | Harbor task directory, trial results |
| Certification and review | `certify.py`, `policy.py`, `review.py`, `residuals.py`, `report.py` | Certificate, review log, report |
| Model runtime | `llm.py` | Provider interface (Anthropic, OpenAI, Gemini, Ollama, offline replay) with a cost ledger and budget |
| Workbench | `server.py`, `templates/` | Local web console (FastAPI + Jinja2) |

## Results on pallets/click 8.5.1

| Task | Harbor task ID | Feature | Files changed | Feature tests |
|---|---|---|---|:---:|
| M1 | `click-response-files` | Response files (`@args.txt` expands to arguments) | `core.py` | 22 |
| M2 | `click-duration-type` | `Duration` parameter type | `types.py`, `__init__.py` | 23 |
| M3 | `click-choice-prefix` | Opt-in unique-prefix matching for `Choice` | `types.py` | 18 |
| M4 | `click-option-conflicts` | Mutually exclusive options (`conflicts_with`) | `core.py`, `types.py` | 19 |
| M6 | `click-sensitive-options` | Sensitive options that never show their value | `core.py` | 15 |

Across all five tasks:

| Check | Result |
|---|---|
| Existing Click tests used as regression guards | 2,434, stable over 3 Docker census runs, 0 flaky |
| Wrong twins | 55 tested, **0 survived** (45 caught by the targeted requirement, 10 by others) |
| Code mutants | **110 of 111 killed**. The survivor is an error-message wording the contract leaves unspecified. |
| Harbor 0.25.0 oracle agent | 1.0 on every task |
| Harbor 0.25.0 nop agent | 0.0 on every task |
| Cross-task independence | No shared feature tests between any pair of tasks |

The source data is in [`evidence/baseline_comparison.json`](evidence/baseline_comparison.json) and [`evidence/phase-f/click/`](evidence/phase-f/click/).

## Quickstart

**Requirements:** Python 3.12, [uv](https://docs.astral.sh/uv/). Docker and Harbor 0.25.x are needed only for container and Harbor runs.

```bash
git clone https://github.com/priyansh-narang2308/crucible.git
cd crucible
uv sync
```

Run the deterministic test suite (no Docker or network needed):

```bash
uv run pytest -m "not docker and not harbor"
```

Start the Workbench, then open port 8000 on your machine in a browser:

```bash
uv run crucible serve --port 8000
```

Build the static site (all tabs, plus the Live Lab running pytest in the browser through Pyodide), as deployed to the live prototype:

```bash
uv run python scripts/build_static.py site/
```

Or run the Workbench as a container, where the Live Lab runs on the server:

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
src/crucible/   engine, CLI, provider runtime, Workbench
tests/          unit, engine, policy and UI tests
evidence/       hashed run evidence (phases B to F)
docs/           architecture, Harbor specification and phase reports
fixtures/       synthetic projects and recorded model replays
presentation/   submission deck
```

## Scope and limitations

- **How the Click tasks were built:** the contracts, reference solutions and tests for the five Click tasks were written by hand under the same isolation rules the pipeline enforces. The automated builders (`crucible generate`) are demonstrated end to end on fixture projects, with recorded model replay.
- **No task is fully certified yet:** certificates are `PROVISIONAL`. Residual risk R-A is open: regression results are observed inside the candidate's container, so a hostile patch could in principle interfere with them. Full certification requires an independent verifier container. That is shown working on Harbor 0.26 fixtures, but not yet on the Click tasks.
- **Models and cost:** all recorded runs use offline replay or a local model (`gemma4:e2b` through Ollama). Paid model API spend was $0.

## Team

**The Blacklisted** · Team leader: Priyansh Narang
