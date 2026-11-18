# Phase 3 — current-state audit and phase plan

**Date:** 2026-11-18. **Repository:** `crucible/` at `747e4a3` (branch `main`). The working tree was clean before this document was added.

**Method:** every claim below was re-checked against the code, the installed tools or files on disk during this audit. Claims taken from earlier reports without re-checking are marked *(prior report)*.

**Phase 1 of the brief (this document) changes no code.**

---

## 1. Repository and history

| Item | State (checked) |
|---|---|
| Branches | `main` only |
| Remote | **none configured**. The repo is local-only, so it is not yet on GitHub |
| Commits | **31** in total, all authored as `Priyansh`, none with an AI co-author trailer. The brief's "eight commits" are the last eight (`f1e35af`…`747e4a3`, the Tier 1 audit work); the 23 before them are the original scaffold, verifier, fixture and Harbor commits. All 31 are preserved |
| Layout | `src/crucible/` is a flat module layout (17 modules plus `verifier/`). Also `tests/{unit,security,harbor,realrepo,e2e}`, `fixtures/minishop`, `docs/TIER1_AUDIT_REPORT.md`, `pyproject.toml`, `uv.lock` |
| Missing for submission | `README.md`, `LICENSE`, `.env.example`, `budget.toml.example`, CI config, `evidence/` (all evidence is in git-ignored `build/`), architecture/Harbor/methodology docs inside the repo |
| Protected files | `research/crucible-v2/17_BASELINE_PREREGISTRATION.md` sha256 `2236083885ee…fc17` **matches** the hash recorded in doc 15. `Template.original.pptx` (sha256 `e62d0d3b…`) is the untouched original. `Template.pptx` (`e462e3f2…`) **was edited on 18 Nov (slide 1 only)** at the user's request; the Phase 3 deck will be a new copy made from `Template.original.pptx` |

## 2. Environment and tools

| Item | State (checked) |
|---|---|
| Python | 3.12.12 (uv-managed `.venv`) |
| Harbor | **0.26.0** (`importlib.metadata`), pinned in `pyproject.toml` dev group and `uv.lock` |
| pytest / pyyaml | 8.3.3 / 6.0.3 |
| `anthropic` SDK | **not installed**. `AnthropicProvider` imports it lazily, so no live call is possible without adding it |
| `ANTHROPIC_API_KEY` | **present in the shell environment** (value not read). There is **no `budget.toml`**, so `crucible generate` refuses to run, and no spend has been approved. Harbor's own `check` / `analyze` default to `claude-code` with Claude models and would spend money too, so they sit behind the same gate |
| Docker | **daemon not running at audit time** (`docker.sock` missing). All Docker evidence below comes from runs earlier today. Docker resources were neither listed nor touched in this audit |
| Disk | 37 GiB free on `/` |
| Harbor CLI surface (0.26.0) | `lint`, `check` (rubric, LLM agent), `analyze` (trajectories, LLM agent), `run`/`job`, `trial`, `exec`, `dataset`, `view`, `hub`, `publish`/`upload`/`download`, `agent list`. Agents include `oracle`, `nop`, `claude-code`, `codex`, `aider`, `mini-swe-agent`, `gemini-cli` and about 40 more |
| `harbor lint` on our packages | **Run in this audit**: `--select ALL --json` on `build/harbor/tasks/minishop` and `build/fixture-srclayout-roots` returns `[]`, exit 0. The 0.26.0 rules include `agent-image-test-leak`, `verifier-runtime-install`, `verifier-network-download`, `unpinned-python-dependency` and `root-agent`. Lint passing is not evidence that a task is correct |

## 3. What actually ran, and what is synthetic

| Evidence | Kind | Where | Status |
|---|---|---|---|
| Unit suite 95/95 | real execution, pure Python | `build/evidence/matrix/unit.xml` | Re-runnable without Docker |
| Security suite 34/34 (23 verifier attacks, 8 certification, 3 src-layout/deps) | real execution, Docker, **FIXTURE** | `build/evidence/matrix/security.xml`, `build/evidence/test_verifier_attacks/` | Run 18 Nov |
| Harbor suite 9/9 (H1–H8 plus H8 control: oracle, nop, twin, transfer edge cases, regrade, export-hook race) | real Harbor 0.26.0 trials, **FIXTURE**, **no dependency layer** | `build/harbor/jobs/`, `build/evidence/matrix/harbor.xml` | Run 18 Nov |
| Real-repo suite 3/3 | real Docker baseline on **this repo (self)**, not the organiser repo | `build/evidence/realrepo/self_baseline.json` (84/84 stable ×3) | Run 18 Nov |
| E2E CLI 2/2 | real execution through the Docker verifier, **FIXTURE**, result WEAK | `build/evidence/e2e/` | Run 18 Nov |
| LLM roles, pipeline, replay | **SYNTHETIC**: scripted doubles and a fake SDK client. No model output exists | `tests/unit/test_p2.py` | — |
| Fixture review (`review.yaml`) | **self-authored, non-independent** | `fixtures/minishop/review.yaml` | Caps everything at WEAK |
| Organiser repository | **not received, never run** | — | — |
| Doc 17 baseline experiment | **not run** | — | — |
| `metric.py` dataset metric not loaded on the local dataset path | earlier spike *(prior report)* | `research/crucible-v2/spike-evidence/ds_metric*.log` | Not re-checked on the current config |

**Risk:** all of Crucible's own evidence sits in git-ignored `build/`. It is reproducible, but neither versioned nor shareable. Phase B will move curated evidence into a committed `evidence/` folder.

## 4. Brief Part 2 gaps, checked against source

| # | Gap | Finding in code | Severity |
|---|---|---|---|
| 2.1 | Reference implementer sees private scenarios | **Confirmed leak.** `roles.implement_reference` sends `yaml.safe_dump(contract)`, the **full** contract including private scenarios and their `expect` values. `generate_twins` does the same. Only `add_private_scenarios` filters to public | **Critical**: the reference could be fitted to hidden tests |
| 2.2 | Automated repair cycle | **Not implemented.** `certify` writes `repair_packet.md` and stops. No `test_repairer` call, no re-validation, no loop bound | High |
| 2.3 | Holdout affects certification | **Confirmed: it does not.** `attribution.task_status` reads reference/base rewards, requirement statuses and leak-scan blockers only. Holdout counts are reported but never gate status. No threshold configuration exists | **Critical**: a task could be CERTIFIED with 0% holdout detection |
| 2.4 | Reviewer independence | **Confirmed self-declared.** `ReviewLog.record(independent=...)` stores whatever the caller passes, and `certify` trusts it. The contract author's identity is not recorded anywhere. Conflicting verdicts overwrite each other (dict fold, last one wins) | High |
| 2.5 | R-A regression forgery | **Open.** The regression layer still trusts candidate-process JUnit (A10b/A10c succeed). Listed in certificates, but nothing blocks a status from implying the layer is secure | High (trust claim) |
| 2.6 | Harbor with dependency layer | **Never run.** The dependency layer and import roots were tested only through `DockerJudge`, not through Harbor `run`. No permissioned non-fixture repo has been packaged | High |

**Other gaps found:**
- **`task.toml [metadata]`** lacks a task id, certification run id, evidence references and environment image digest (§3.1 of the brief). Present: contract hash, repo commit, tree hash, lockfile hashes, base image, Harbor version, Crucible commit.
- **No `NOT_RUN` status.** Certificate statuses are CERTIFIED / WEAK / NOT_CERTIFIED only; a skipped gate cannot be represented distinctly (brief Part 6).
- **Harbor diagnostics are not wired into the pipeline.** `harbor lint` is never called from Crucible code (it was run by hand in this audit). Oracle and nop are exercised only in `tests/harbor`, not in `crucible certify`. `claude-code` and other agents have never run.
- **Pipeline stages are not typed objects.** Typed stages with explicit states, timeouts and logs do not exist yet (brief Part 4).
- **Twin generator** receives the full contract, private scenarios included. That biases twins towards the hidden tests; it is fixed together with 2.1.

## 5. Security residuals (current)

| Id | Residual | State |
|---|---|---|
| R-A | Targeted JUnit forgery of the regression layer | **Open** (high) |
| R-B | DNS/ICMP allowed by Harbor's no-network sidecar | Open (medium) |
| R-D | Kernel/Docker escape; memory beyond the container cap | Untested (medium) |
| R-E | `.gitattributes` alters agent export line endings | Open (low) |
| R-F | Setuid bits cannot travel via patch | Defence in depth (low) |
| R-G | Hardening tested on the fixture and self only | Open until run on the organiser repo |

## 6. Engineering decisions (taken, not deferred)

1. **No package restructure for its own sake.** The flat `src/crucible/*` layout stays. New subsystems arrive as subpackages only where they are new: `crucible/harbor/`, `crucible/pipeline/` stages, `crucible/ui/`. Moving 17 working modules would break no test but would churn every import for no judge-visible benefit.
2. **R-A fix approach:** remove candidate-written JUnit from the trust path. The trusted judge runs each regression test id in its own untrusted pytest process and reads only the **process exit status**, using judge-generated ids, and judge-held random tripwire names in separate processes. A forged JUnit file is then irrelevant, because pytest's exit code is set by the interpreter exit. Residual to evaluate: candidate code calling `os._exit(0)` during import. That is countered by a per-process must-fail tripwire run in the same interpreter configuration, plus a check that the target test was collected (`--collect-only` in a separate process). If this cannot be made sound, certificates will carry `regression_trust: "advisory"` and **CERTIFIED will be impossible**, with WEAK as the ceiling.
3. **Holdout gate thresholds** go in `crucible/certification.toml` (committed and hashed into each certificate): minimum valid denominator, minimum attributed-detection share, maximum unresolved share, and timeout/invalid policies.
4. **Reviewer registry:** `team.toml` holds stable reviewer ids and roles. Contract authorship is recorded at generation time, either as an LLM role with its model id or as a human id. Independence is **computed** (reviewer ≠ author, reviewer not the model that authored it), never passed in. Conflicting verdicts are kept and must be resolved by an explicit `resolution` entry.
5. **Harbor is the execution engine for agent trials.** Crucible calls `harbor run` / `harbor job regrade` / `harbor lint` and parses Harbor's own `result.json`; it does not re-implement trials. `DockerJudge` stays as the fast, offline certification judge, the same image Harbor uses as its verifier, and every certificate also records a real Harbor oracle and nop trial.
6. **Workbench stack:** FastAPI + Jinja2 server-rendered pages + HTMX (vendored, no Node build), backed by the same JSON artifacts the CLI writes. Background jobs run in a process pool with an on-disk job log. UI tests use FastAPI's TestClient, plus a small Playwright smoke test if a browser is available.
7. **Compatible real repo for 2.6** (before the organiser repo arrives): a small, permissively licensed pure-Python library with a pytest suite and pinned deps, downloaded **only with your OK**. Proposed: `python-slugify` (MIT) or `tomli` (MIT). The snapshot stays in the git-ignored `build/` and is never redistributed.

## 7. Phase plan (dependency order; one phase per review)

| Phase | Scope (brief parts) | Gate to start | Exit criteria (all executed, none simulated) |
|---|---|---|---|
| **A — Audit** *(this doc)* | Part 1 | — | This report |
| **B — Correctness closure** | 2.1 role-input isolation with per-role prompt-inspection tests; 2.3 holdout gate + `certification.toml` + `NOT_RUN`; 2.4 reviewer registry and computed independence; 2.2 bounded repair loop (replay-tested offline); 2.5 R-A redesign + adversarial tests, or a trust cap; committed `evidence/` | Docker running | All suites green; A10b/A10c either denied or certificates capped; no status reachable with a failed or unexecuted gate |
| **C — Harbor first-class** | 3.1 metadata; 3.2 dependency environments; 2.6/3.3 a real permissioned repo through `harbor run` (oracle, nop) with the dependency layer; 3.5 network-policy experiments; 3.6 job ingestion and regrade; 3.7 `harbor lint` as a mandatory gate; 3.8 metric reproduction | Docker; your OK on the external repo | Harbor trial evidence for a non-fixture repo with dependencies; lint gate in `crucible certify` |
| **D — Pipeline and certificate v2** | Part 4 typed stages, Part 6 certificate schema (JSON + Markdown), cost and timeout per stage | B, C | `crucible run` end-to-end on the fixture and the real repo |
| **E — Organiser repo and task variety** | Part 5, 2.6 repeat, R-G re-run | Organiser repo; budget | ≥ 3 behaviourally distinct tasks, each with a certificate (any status), and rejections recorded |
| **F — Baseline experiment** | Part 11 / doc 17 | Budget; seeds and acceptance examples hashed | Pre-registered results with denominators |
| **G — Workbench UI** | Part 7 | D's schemas stable | Every view reads real artifacts; UI tests |
| **H — Repository and CI** | Part 8 (README, docs, LICENSE, CI, examples) | G | Clean-clone install and test run |
| **I — Deck and demo** | Parts 9, 10, 14 | E, F results | `.pptx` from `Template.original.pptx`, PDF, notes, demo script, recording |

**Calendar fit** against the 6 Dec deadline:
- B and C: 18–22 Nov
- D and E: 22–26 Nov (E depends on the organiser repo)
- F: 26–30 Nov
- G: 27–30 Nov, in parallel with F
- H and I: 1–4 Dec
- Buffer: 5 Dec

## 8. Inputs needed from the team (blocking later phases, not Phase B)

1. **Start Docker Desktop** (needed from Phase B on).
2. **API budget:** a team-written `budget.toml` with `max_usd` and prices copied from the provider's price page. Needed for C's `claude-code` trial and for E and F. An API key is present in the shell, but nothing will spend without this file.
3. **Organiser repository and challenge spec** (Phase E), including its licence and redistribution terms and the official demo duration.
4. **Team roster** for `team.toml`: names, roles, who may review whose contracts (Phase B uses placeholders marked `UNASSIGNED` until then).
5. **OK to download one small MIT-licensed repo** for Phase C (see decision 7).
6. **GitHub:** remote URL and visibility (private until the submission rules are verified).
