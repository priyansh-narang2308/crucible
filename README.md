# Crucible

**A Certified Coding-Task Factory for Harbor**  
*Innodata Frontier AI Hackathon 2026 · Track 1 (Coding Task Factory)*  
**Team:** The Blacklisted (Team Leader: Priyansh Narang)

---

Crucible transforms real software repositories into realistic, versioned, and trustworthy feature-development tasks for evaluating AI coding agents.

Its central differentiation: **Crucible generates coding tasks, challenges their hidden tests with deliberately incorrect implementations (adversarial wrong twins and AST mutations), and evaluates the resulting tasks through Harbor.**

```
Repository Intake & AST Intel
          │
          ▼
   Feature Discovery ──[Human Approval]──► Approved Contract
                                                  │
                                                  ▼
                                      Dual-Blind Construction
                                  ┌───────────────┴───────────────┐
                                  ▼                               ▼
                         Reference Solution                 Hidden Tests
                                  │                               │
                                  └───────────────┬───────────────┘
                                                  ▼
                                     Adversarial Certification
                              (Wrong Twins + AST Mutants + Holdout)
                                                  │
                                                  ▼
                                      Harbor Task Package
                                   (Isolated Container + Sidecar)
                                                  │
                                                  ▼
                                         Harbor Evaluation
                                  (Oracle: 1.0 · Nop: 0.0 · Agents)
                                                  │
                                                  ▼
                                      Evidence Quality Certificate
```

---

## Key Achievements & Validated Evidence

- **Native Harbor 0.25 & 0.26 Integration:** Task packages compliant with Harbor schemas. Evaluated with separated verifiers, patch transfer, and containerized network isolation.
- **Five Approved Tasks on Pallets/Click 8.5.1:** Complete, non-trivial feature tasks (`click-response-files`, `click-duration-type`, `click-choice-prefix`, `click-option-conflicts`, `click-sensitive-options`).
- **Zero False Acceptances (100% Twin Kill):** 55 adversarial twins tested across all 5 tasks. 45 attributed to target requirements; 0 survived.
- **99.1% Mutation Score:** 110 of 111 automatic AST code mutants killed across the 5 click tasks.
- **100% Harbor Gate Accuracy:** 5/5 tasks score 1.0 under Harbor Oracle (reference patch) and 0.0 under Harbor Nop (empty patch).
- **Zero Regressions:** Click's existing test census of 2,434 tests runs pass-to-pass across all tasks.
- **1,497 Hashed Evidence Artifacts:** Every trial, trajectory, and verification log is cryptographically preserved in `evidence/`.
- **Zero Cloud / API Spend:** $0.00 incremental spend. All tasks reproducible offline via deterministic replay cassettes and local execution.

---

## Quickstart

### Prerequisites
- Python 3.12 (`>=3.12,<3.13`)
- `uv` package manager (`>=0.8.19`)
- Docker Desktop (optional for unit tests; required for full Harbor container trials)

### 1. Installation
Clone the repository and install dependencies using `uv`:

```bash
cd crucible
uv sync
```

### 2. Run the Test Suite
Run the 280+ deterministic unit, flow, policy, and UI tests (no Docker required):

```bash
uv run pytest -m "not docker and not harbor"
```

To run all tests including Docker fixture verifiers (requires Docker running):

```bash
uv run pytest
```

### 3. Launch the Crucible Workbench UI
Launch the server-rendered FastAPI + HTMX developer workbench:

```bash
uv run crucible serve --port 8000
```
Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser to inspect repository intelligence, tasks, verification logs, Harbor runs, and certificates.

Alternatively, open the pre-built single-file static dashboard without starting a server:
```bash
open ui/dist-single/index.html
```

---

## CLI Reference

Crucible provides 10 core subcommands:

```bash
# 1. Compatibility check for an unfamiliar repository
crucible intake /path/to/repo --out build/intake

# 2. Extract AST interfaces and run test suite census
crucible profile /path/to/repo --baseline --out build/profile.json

# 3. Assemble and package a Harbor-ready task
crucible package --repo /path/to/repo --contract contract.yaml \
                 --reference reference/ --name my-task --out build/task

# 4. Challenge hidden tests with wrong twins and mutants
crucible certify --task build/task --contract contract.yaml \
                 --reference reference/ --twins twins.yaml \
                 --mutate src/click/core.py --review-log review.jsonl \
                 --workdir build/cert

# 5. Run Harbor 0.26 verification gates (lint, oracle, nop, regrade)
crucible harbor-check --task build/task --workdir build/harbor

# 6. Record human review or feature approval
crucible review --log review.jsonl --contract contract.yaml \
                --who "human:reviewer" --action "approve"

# 7. Bind certification policy to content hash
crucible policy-approve --who "human:owner" --policy certification.toml

# 8. Generate multi-task quality report
crucible report --cert cert1.json cert2.json --out build/report

# 9. Autonomous LLM task generation (budget-guarded)
crucible generate --repo /path/to/repo --seed seed.md --workdir build/gen \
                  --provider anthropic --budget budget.toml

# 10. Start the interactive Workbench UI
crucible serve --host 127.0.0.1 --port 8000
```

---

## Architecture & Certification Methodology

### 1. Dual-Blind Construction
Crucible separates task construction into two isolated boundaries:
- **Reference Implementer:** Receives public contract rules, interfaces, and public examples. Never sees hidden tests or private scenarios.
- **Test Author:** Receives contract rules and interfaces. Never sees the reference implementation or solution patch.
- **Attribution Witness:** Tests are executed against near-miss wrong twins. A test failure is credited as an intentional kill only if it breaks the specific target requirement without causing collateral damage to other requirements or baseline regression tests.

### 2. Harbor Container Isolation
Each generated task adheres to the official Harbor standard:
- Separate verifier container (`task.toml` schema 1.4).
- Patch collected from `/crucible_out/agent.patch`.
- Evaluated agent container runs unprivileged (`uid 65534`).
- Strict network isolation: agent network disabled; verifier network restricted.
- `/tests` and `/solution` directories are completely unmounted during agent execution.

### 3. The 18-Gate Certification Gauntlet
Before a task is certified, it must pass 18 automated gates across 4 stages:
1. **Harbor Hygiene:** Static lint clean, schema valid, dependencies pinned.
2. **Execution Integrity:** Oracle = 1.0 (solvable), Nop = 0.0 (non-vacuous).
3. **Adversarial Adequacy:** Wrong-twin kill rate = 100%, AST mutation score $\ge 90\%$.
4. **Regression Trust & Provenance:** Pass-to-pass regression suite preserved, human approvals hash-chained.

---

## Security Threat Model & Known Residuals

Crucible adheres strictly to Gravitas Engineering standards: **Report what actually happened, not what was intended.**

- **Residual R-A (Open):** Regression tests execute inside the container running candidate code. While sub-process isolation, JUnit cross-checking, and shadow test renaming prevent targeted tampering by test identity, a targeted exploit keyed directly on test source content remains theoretically possible. Policy mandates `independent_oracle` for full `CERTIFIED` status. Because Crucible operates with `isolated_targetable` trust, tasks carry a **PROVISIONAL** certificate ceiling. We explicitly refuse to fabricate certainty or weaken thresholds.
- **Residual R-B (Mitigated):** Verifier network allows DNS lookups to the resolver. Mitigated by strict offline firewall configurations in Docker.
- **Residual R-E (Mitigated):** `.gitattributes` could alter line endings in exported agent patches. Guarded by exporting patches with `core.attributesFile=/dev/null`.

---

## Validated Click Tasks Inventory

| Task ID | Feature Description | F2P Tests | P2P Census | Oracle / Nop | Mutation Score | Twins Attributed |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **M1** | `@file` response file expansion | 22 (+1 guard) | 2,435 | 1.0 / 0.0 | 97.0% (32/33) | 10 / 11 (0 survived) |
| **M4** | `Option(conflicts_with=...)` | 19 | 2,434 | 1.0 / 0.0 | 100.0% (23/23) | 7 / 11 (0 survived) |
| **M2** | `click.Duration` parameter type | 23 | 2,434 | 1.0 / 0.0 | 100.0% (26/26) | 10 / 11 (0 survived) |
| **M3** | `Choice(allow_prefix=True)` | 18 | 2,434 | 1.0 / 0.0 | 100.0% (10/10) | 8 / 11 (0 survived) |
| **M6** | `Option(sensitive=True)` | 15 | 2,434 | 1.0 / 0.0 | 100.0% (19/19) | 10 / 11 (0 survived) |

---

## Project Structure & Evidence Index

```
crucible/
├── src/crucible/          # Core Python engine (intake, profile, package, certify, llm, server)
├── factory/click/         # 5 Complete task packages on pallets/click 8.5.1
├── evidence/              # 1,497 Cryptographically preserved execution records
│   ├── phase-b/           # Contract correctness closure evidence
│   ├── phase-c/           # Harbor 0.26 integration & regrading evidence
│   ├── phase-d/           # Generation engine & test repair logs
│   ├── phase-e/           # Generalization and multi-repository intake audits
│   └── phase-f/           # Pallets/Click end-to-end task evidence & agent trajectories
├── ui/                    # Standalone evidence dashboard (dist-single/index.html)
├── docs/                  # 16 In-depth technical architecture and phase reports
├── tests/                 # 396 Automated pytest tests (unit, flow, security, ui, harbor)
├── pyproject.toml         # Dependency specification (Python 3.12, uv-build)
└── certification.toml     # Official 18-gate certification policy configuration
```

---

## License & Third-Party Disclosures

- **Crucible Engine:** Licensed under the Apache License, Version 2.0.
- **Harbor Framework:** Apache-2.0 (Harbor 0.26.0 / 0.25.0).
- **Target Repository (pallets/click):** BSD-3-Clause (`pallets/click` 8.5.1, base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
- All runtime dependencies are permissively licensed (PyYAML: MIT, FastAPI: MIT, Jinja2: BSD-3-Clause, Uvicorn: BSD-3-Clause).
