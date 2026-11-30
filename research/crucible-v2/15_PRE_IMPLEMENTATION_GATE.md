# 15 — Pre-implementation gate (CRUCIBLE V2.1)

**Date:** Wed 18 Nov 2026.

**Decision:** **GO for Tier 1, conditional on the supplied repository** (expected at the explainer, Thu 19 Nov). Repo-independent Tier 1 work starts now. See §10.

**Companion documents (new; nothing in `00`–`14` was edited):**
- `16_VERIFIER_THREAT_MODEL.md`
- `17_BASELINE_PREREGISTRATION.md`
- `18_SWE_ABS_NOVELTY_CORRECTION.md`
- `v21-evidence/`

**Code:** `innodata/crucible/`. Nothing has been committed yet. Its parts:
- `src/crucible/`: `contract`, `attribution`, `holdout`, `flow`, `mutate`, `package`, `judgerun`, `certify`, and `verifier/{judge,runner,export_patch.sh,…}`;
- `tests/`: unit, security and harbor.

> **Label.** Every executed result in this document comes from **one FIXTURE task** (`crucible/fixtures/minishop`, a 3-requirement discount-code feature on a 30-line cart module). None of these numbers is a result on the supplied repository, and none may be presented as one.

**Execution summary (FIXTURE):**
- **82 / 82 automated tests pass** (`uv run pytest tests`, 194 s): 45 unit, 23 verifier attacks and controls, 5 end-to-end certification, 9 Harbor 0.26.0 trials.
- **API spend: $0.** No model calls were made.
- Docker was restarted to run these tests (the daemon had been stopped).

---

## 1. Issues resolved

| # | Gap (V2.1 brief) | Resolution | Evidence |
|---|---|---|---|
| 1 | Verifier security | The trusted judge (root, stdlib only, never imports candidate code) is split from the untrusted runner (uid 65534, `no_new_privs`, capabilities cleared, rlimits, `python -I`). Expected values sit in a root 0600 file that is compared after every 65534 process is killed. A threat model with a per-process writable-path table is in doc 16. | 14 tampering techniques defeated, each paired with a wrong implementation. Controls prove the attacks are real (A03 control, H8 control). `v21-evidence/security/` |
| 1a | Patch traversal and symlinks | Header path checks; `git apply` symlink refusal; escaping symlinks removed after apply | A01, A02, C05 |
| 1b | Test/config tampering, `conftest`, `sitecustomize`, `.pth`, shadowing | Protected globs restored from pristine; import-hook files removed; trusted `-c` ini; append import mode | A04–A07, A17 |
| 1c | JUnit manipulation | Random-name must-pass and must-fail tripwires; DTD/entity rejection; size cap; duplicate testcase → tamper | A08, A10, A14. **Targeted forgery remains open: §2 O1** |
| 1d | Writable outputs; interference with result collection | Root-owned `/logs/verifier`; stale-file removal; exclusive, no-follow writes; kill before read | A11, A15 |
| 1e | Agent-side export tampering (git config, filters, `.gitignore`, lingering processes) | Fresh git dir; root-owned base snapshot; base `.gitignore` only; **every agent-uid process killed before export** (new in V2.1) | H6, H8 (with control) |
| 2 | Requirement-level certification | Every scenario is tagged with requirements. Twins and mutants are classified as `attributed`, `collateral`, `misattributed`, `survived` or `invalid`, with isolation required for credit. Survivor adjudication: `true_miss`, `permitted` or `unresolved`. Status rules are in §4. | `certify/certificate.json`. The deliberately mislabelled control is `misattributed`. The double-discount twin is `collateral` and gets no credit |
| 3 | Holdout integrity | The ledger enforces seal → freeze → score-once. Hashes cover every holdout file **and the manifest itself** (new: a manifest-rewrite attack is now detected). Operator sets are disjoint. Full denominators are reported. `crucible.flow` refuses holdout, judging-set and acceptance artifacts in any role's prompt, by kind, path, hash or content shingle. | Unit tests: lifecycle, disjointness, manifest rewrite, flow leaks. Certificate ledger is `[seal, freeze, score]` |
| 4 | Contract quality | The validator requires, per requirement, a public positive, a public negative, a boundary and a private scenario. Other checks: grounding against the repo AST, instruction contains every public example verbatim, non-goals non-empty, and a review bound to the contract hash, with alternative readings resolved by scenario and human interventions logged. | **The validator caught a real gap in our own fixture:** R2 had no public positive. S2e was added; this manual correction is disclosed in the contract and the review log |
| 5 | Fair baseline | Pre-registered (doc 17): equal repair cap and token budget; one sealed common judging set built from a human seed reference against a fixed seed interface; B1 and B2 (an SWE-ABS-style strengthener); intention-to-treat failure and cost accounting. **Not run** (§2 O4) | doc 17, SHA-256 in §5 |
| 6 | SWE-ABS | Full paper and code read. Six V2 claims corrected, including: it does have a held-out evaluation set and independent human validation; it does per-test attribution of false rejections; 19.71% → **2,184 / 11,041 = 19.78%** | doc 18 |
| 7 | Harbor regression tests | 9 real-trial tests on pinned 0.26.0, all FIXTURE: oracle = 1 as non-root uid 1000; nop = 0; wrong twin via `--ae` = 0; binary, executable, deleted and `.gitignore`-hidden files transferred, with final modes checked in the verifier; regrade 1 → 0; verifier and agent egress blocked at application level; no hidden-suite files in the agent filesystem (with positive control); export-hook daemon kill | `tests/harbor/`, `v21-evidence/harbor/` |
| 8 | Base image drift | Pinned by index digest `python:3.12-slim@sha256:5e2bdb1b0d54…fa5b` | `package.py` |

**Corrections of our own earlier statements, found during V2.1:**
- **Network probe.** A raw-TCP probe first reported the verifier's network as `open`. Harbor's Docker "no-network" is a transparent proxy (gost + nftables) that accepts TCP locally and refuses after sniffing, so a raw TCP connect proves nothing. Probes are now application-level, and both report blocked. See doc 16, R-C.
- **Mislabelled control.** The first certification run counted the deliberately mislabelled control twin towards R3 and REJECTED R3. Controls are now classified but excluded from status.

## 2. Issues still open

| Id | Issue | Severity | Plan |
|---|---|---|---|
| **O1** | **Targeted in-process forgery of the regression layer** (A10b/A10c). Candidate code can rewrite JUnit for exactly the repo's public test ids. A broken *regression* is then accepted. The *feature* layer, which carries all requirement credit, is not affected. | Medium | Accepted for Tier 1. It is disclosed in every report. `harness_refs` flags naive cases without changing reward. Tier 2 fix: run regression obligations judge-side |
| O2 | DNS and ICMP to the resolver are allowed by Harbor's Docker egress sidecar. External lookups failed in our probes, but this is not proven closed | Low | Disclosed. Only scenario inputs are reachable from uid 65534 |
| O3 | **Independent contract review** does not exist yet. The fixture review is self-authored and labelled non-independent, which caps every requirement at WEAK | **Blocks CERTIFIED** | Tier 1: a reviewer role that never saw the contract-author transcript (a different model configuration), plus a human spot check of ≥ 1 task, logged |
| O4 | Baseline experiment not run; B1, B2 and the Crucible LLM roles are not built; **no API budget configured** | Blocks Tier 2 | Budget must be set by the team (`budget.toml`) before any model call |
| O5 | Survivor adjudication is manual and was not done. Two discovery survivors are `unresolved`: `_CENT 0.01→0.02` (quantize uses only the exponent, so it behaves the same on every probe; **no equivalence claim**) and the SAVE10 minimum `0.00→0.01` (empty-cart behaviour is unspecified by the contract) | Low | Tier 1: an adjudication file per task, with a human signature. The second survivor shows a real contract gap; it should become a non-goal or a scenario |
| O6 | Only one repo, one language, and a trivial module | High (generality) | Tier 1 runs everything on the supplied repo |
| O7 | `.gitattributes` eol conversion at export (doc 16, R-E) | Low | One-line fix in Tier 1 |
| O8 | `ICML 2026` venue and the `78.80 → 62.20` SWE-ABS figures are not re-verified | Low | Check before quoting |

## 3. Exact trust boundaries

Doc 16 §3–§4 holds the diagram and the writable-path table. In short:
- **The trusted computing base is:** `judge.py`, `export_patch.sh`, the digest-pinned verifier image, Harbor 0.26.0 and Docker.
- **Untrusted:** the agent (uid 1000), `/app`, the patch, and every process and file of uid 65534 in the verifier.
- **Order of trust transitions in the verifier:**
  1. root kills 65534;
  2. root builds `/work` (root-owned, read-only);
  3. 65534 runs the runner, then pytest, each with a fresh 0700 output dir;
  4. root kills 65534;
  5. root reads size-capped outputs with no-follow;
  6. root compares against 0600 `expected.json`;
  7. root writes the reward.
- **Order in the agent container:**
  1. the agent finishes;
  2. the root hook kills uid 1000;
  3. the hook exports with a fresh git dir and the base ignore rules.

## 4. Exact certification rules

Implemented in `crucible/attribution.py`; unit-tested and exercised end to end.

**Twin classification** (twin targeted at requirement T). Inputs are the judge's per-scenario pass/fail and per-regression-test pass/fail.
- **invalid:** patch rejected, `export_ok = 0`, a tamper flag, a timeout, or the runner produced no observations.
- **attributed:** ≥ 1 failing scenario tagged exactly `[T]`, **and** no failing scenario that excludes T, **and** no failing regression test.
- **collateral:** something tagged with T fails, but something else also fails. This includes the case where only multi-requirement scenarios fail.
- **misattributed:** only scenarios that exclude T, or regression tests, fail.
- **survived:** nothing fails. A survivor needs adjudication: `true_miss` (the tests are blind), `permitted` (the contract allows this behaviour; a human must justify it), or `unresolved` (the default).

**Untargeted mutants.** `attributed` to R only when every failing scenario is tagged exactly `[R]` and regression passes. Otherwise a kill is `collateral`.

**Requirement status:**

REJECTED if any of the following holds:
- a structural witness is missing (public positive, public negative, boundary, or private scenario);
- the reference fails any of the requirement's scenarios;
- no scenario of the requirement fails on the base;
- the review is not clean (hash mismatch, a disagreeing verdict, or an unresolved alternative reading);
- any `true_miss` survivor;
- any `misattributed` twin.

Else WEAK if any of the following holds:
- no `attributed` twin;
- fewer than 2 valid twins, excluding `permitted` survivors;
- an attributed twin that was not reviewed;
- any `unresolved` survivor;
- **the review is not independent of the contract author** (new in V2.1).

Else CERTIFIED.

**Reported counts:** generated, invalid, valid, killed_any, killed_attributed, killed_collateral, misattributed, survived_true_miss, survived_permitted, unresolved, and `adequacy_attributed = killed_attributed / (valid − unresolved − permitted)`. Collateral kills are never credited to a requirement. **No equivalence claim** is ever made from finite inputs.

**FIXTURE outcome (one task, self-review):**

| | Generated | Invalid | Attributed | Collateral | Misattributed | Survived (unresolved) | killed_any |
|---|---|---|---|---|---|---|---|
| Discovery mutants (relop, const, bool, return_none) | 12 | 0 | 2 (both R2) | 8 | 0 | 2 | 10 |
| **Holdout** mutants (arith, raise_to_pass, membership), sealed before freeze, scored once | 5 | 0 | 2 (R1, R2) | 3 | 0 | 0 | 5 |
| Targeted twins (5) | 5 | 0 | 4 | 1 (double discount) | 0 | 0 | — |

- **Status:** R1 WEAK (non-independent review). R2 and R3 WEAK (non-independent review, and only one hand-written twin each).
- **Reading:** all 5 holdout mutants were killed, but only 2 of 5 kills are isolated to a single requirement, because `total()` is shared by every requirement.
- Attributed adequacy is the honest headline number; killed_any is never reported without it.

## 5. Exact baseline protocol

**Pre-registered in doc 17:**
- `17_BASELINE_PREREGISTRATION.md`, SHA-256 `2236083885ee64a0c24f4b919a5c67e1222e8ef29b15b41d63bbaa8b5332fc17`.

**Summary:**
- **Arms:** B1, B2 and Crucible.
- **Shared by every arm:** model (Sonnet 5.5), context pack, a per-task budget of 400k input + 60k output tokens, repair cap R = 3, and the identical hardened Harbor verifier.
- **Seeds:** N = 12 (8 if the budget forces it), × 3 repeats, with seed order randomised in advance.
- **Human-written before any arm runs, and hashed:** acceptance examples, seed reference, and alternative-correct implementations.
- **One sealed common judging set:** holdout-operator mutants plus judge-config LLM near-misses of the seed reference. An item is labelled `wrong` only by failing an acceptance example.
- **Metrics:** FAR (primary, paired by seed, Wilson CI plus bootstrap over seeds), correct-rejection rate, requirement blind rate, reference sanity, yield, cost, wall time and failure breakdown.
- **Accounting:** intention to treat.
- **Hypotheses:** H1, H1b (vs B2), H2 and H3. **Not yet run.**

## 6. Final Harbor integration contract (Harbor 0.26.0, verified on the FIXTURE)

```toml
schema_version = "1.4"
artifacts = ["/crucible_out"]
[metadata]            # contract_sha256, crucible_version
[environment]         network_mode = "public"; cpus = 1; memory_mb = 1024
[agent]               timeout_sec = 600; network_mode = "allowlist"; allowed_hosts = [...]; user = "agent"
[verifier]            environment_mode = "separate"; timeout_sec = 300
[[verifier.collect]]  command = "/opt/crucible/export_patch.sh"; timeout_sec = 60; user = "root"
[verifier.environment] network_mode = "no-network"
```

**Package layout:**
- `instruction.md`: rendered from the contract; contains every public example verbatim.
- `environment/`: `Dockerfile` (digest-pinned base; the repo copied to `/app` and to a root-owned `/opt/crucible/base`; user `agent`, uid 1000) and `export_patch.sh`.
- `solution/`: `solve.sh` (oracle; applies `${SOLUTION_PATCH:-reference}.patch`; writes `whoami`, network and hidden-file diagnostics to `/logs/agent`) and `reference.patch`.
- `tests/`, built as the verifier image:
  - `Dockerfile`, which applies `chmod 0600 hidden/expected.json` and then removes itself;
  - `test.sh`, which runs `python3 -I /tests/crucible/judge.py`;
  - `crucible/` (judge, runner, launcher, trusted ini, regression ids, protected paths);
  - `hidden/` (scenarios, expected);
  - `pristine/` (the base repo).
- `evidence/`: contract, plus the certificate in Tier 1. It is never copied into either image.

**Reward keys (`reward.json`):**

| Key | Meaning |
|---|---|
| `reward` | 0 or 1. It is 1 only if there is no tamper flag, every scenario passes and every regression test passes |
| `export_ok`, `patch_ok`, `tamper` | Pipeline and integrity flags |
| `req_<R>` | Per-requirement result |
| `scen_pass`, `scen_total` | Feature-layer counts |
| `reg_pass`, `reg_total` | Regression-layer counts |
| `harness_refs` | Signal only; does not change reward |

- **Consumers must treat `export_ok = 0` as INVALID, not as a wrong solution.**
- `crucible_result.json` holds the full detail, including the verifier network probe, the patch summary and the final file modes.

**Verified behaviours:**
- oracle = 1 and nop = 0;
- separate verifier with application-level egress blocked;
- non-root agent user;
- `--ae` reaches oracle `solve.sh`;
- binary, executable, deleted and `.gitignore`-hidden files transfer;
- `harbor job regrade --job-name` re-scores a replaced patch;
- no hidden-suite files in the agent container;
- `HARBOR_TELEMETRY=off` is required in every invocation.

## 7. Remaining blockers

1. **The supplied repository** (explainer, Thu 19 Nov). Everything repo-specific waits on it: language, test command, flaky quarantine, interface grounding, and the first real task.
2. **An API budget** set by the team. No model-based role can run without it, and the agent will not set one.
3. **An independent reviewer** configuration and one human spot check (O3). Without them, nothing can be CERTIFIED.

None of the open technical issues (§2) blocks Tier 1.

## 8. Revised Tier 1 acceptance criteria (supplied repo, by Sat 28 Nov)

Tier 1 is met only when **all** of the following are true **on the supplied repo**:

1. **Ingest:** the repo profile is produced; the repo's own test suite passes 3 out of 3 on the base; flaky tests are quarantined and listed.
2. **The full verifier attack suite (doc 16) is re-run against a supplied-repo task**, with the same pass criteria. A10b and A10c are expected to remain residual. Any new failure is either fixed or added to doc 16 before shipping.
3. **≥ 5 generated feature tasks**, each with all of the following:
   - contract validator clean; grounding clean; instruction contains every public example;
   - independent review clean, bound to the contract hash, with human interventions logged;
   - Harbor: oracle = 1 twice, nop = 0, `export_ok = 1`, regression all pass on the reference;
   - ≥ 2 valid twins per requirement; every requirement CERTIFIED, or WEAK with reasons printed (no hiding);
   - a holdout sealed before freeze and scored once, with full denominators and both `adequacy_attributed` and `killed_any`;
   - a certificate in `evidence/`, with SHA-256 for the contract, tests, holdout manifest and reference patch.
4. **The full funnel is reported:** seeds attempted → contract valid → reviewed → oracle/nop pass → certified/weak/rejected. Failures are counted, not dropped.
5. **The independent-verification bundle runs:** a third party can run `uv run pytest tests` plus `harbor run -p <task> -a oracle|nop` and reproduce every reward in the report.
6. **A cost ledger:** USD and tokens per task, within the configured budget.
7. **Every FIXTURE result in the submission is labelled FIXTURE.**

Not required for Tier 1: B1, B2, the baseline experiment, a second repo, or an agent benchmark. These are Tier 2, which does not start before criteria 1–6 hold.

## 9. Final implementation sequence

| Day | Work | Exit check |
|---|---|---|
| Wed 18 Nov (now) | Repo-independent work: O7 fix; `crucible.repo` ingest skeleton (pytest discovery, base ×3, flaky detection); certificate writer into `evidence/`; `budget.toml` loader that refuses to call any model without `max_usd` | Unit tests green |
| Thu 19 Nov | **Get the repo.** Ingest it. Write **one hand-made task** on it (contract, reference, twins). Run the attack suite and the Harbor suite on it | §8 items 1 and 2 on one task |
| Fri 20 – Sun 22 Nov | LLM roles behind `crucible.flow`: contract author → alternative-reading probe → **independent reviewer** → reference implementer → scenario author → twin generator. Every prompt is assembled through `flow.assemble` | The first generated task reaches a certificate |
| Mon 23 – Wed 25 Nov | Repair loop (discovery survivors only); adjudication file with a human signature; batch generation | ≥ 5 tasks with certificates |
| Thu 26 – Sat 28 Nov | Funnel report, reproduction bundle, cost ledger, write-up of residuals | **Tier 1 gate (§8)** |
| From Sun 29 Nov | Tier 2, only if §8 holds: B1/B2 and the doc 17 experiment | — |

## 10. Go / no-go

**GO, conditional, starting now.** The decision rule was: "if the outstanding issues are contained and the supplied repository is available, proceed directly to Tier 1".

- **Contained: yes.** Every open issue in §2 is disclosed, bounded, and either non-blocking for Tier 1 (O1, O2, O5, O7, O8) or scheduled inside Tier 1 (O3, O6). O4 is Tier 2.
- **Repository available: not yet.** It is expected at the explainer on Thu 19 Nov. The work that does not depend on the repo (§9, first row) proceeds today. The repo-dependent work starts as soon as the repo is received. **No further research phase.**
- **Automatic NO-GO triggers:**
  - (a) the supplied repo is not Python, or its tests cannot run headless in Docker within 2 days of receipt. Then fall back to the V2 scope triggers in `10`.
  - (b) the attack suite shows a **feature-layer** forgery on the supplied repo that cannot be fixed before Fri 27 Nov.
  - (c) no API budget is set by Sun 22 Nov. Then Tier 1 ships with hand-written contracts only, and says so.
