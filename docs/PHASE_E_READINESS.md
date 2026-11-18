# Phase E readiness: preparation for the organiser repository

**Status: waiting for the official repository and task-interface spec.** Nothing external
was downloaded, nothing was spent ($0), F4 was not built, and the PPT and frontend were not
touched. All existing commits and evidence are preserved; see *Evidence preservation*.

## 1. Intake workflow (run in this order when the repository arrives)

| Step | Command | Runs repo code? | Stop if |
|---|---|---|---|
| 0 | Put the repo under `Developer/innodata/` (outside `crucible/`) and do not modify it | no | — |
| 1 | `crucible intake <repo> --out build/phase-e/intake` | **no** (static, offline, read-only) | any BLOCK |
| 2 | Compare the organiser interface spec with the *Harbor interface* rows below | no | a mismatch harborx can't express |
| 3 | `crucible profile <repo> --baseline --runs 3` (Docker, offline) | yes, sandboxed | flaky or failing tests that the organisers don't explain |
| 4 | `scripts/run_phase_d.py discover --repo <repo>` | no (AST only) | fewer than 3 candidates (go to step 4b) |
| 4b | `… discover --repo <repo> --manual candidates.json` | no | refs don't resolve, or criteria aren't scored |
| 5 | Report compatibility plus the top 3 candidates to the human, then **stop for approval** | — | — |
| 6 | `… approve --candidate <id> --approver human:<id> --quote "<their words>"` | no | — |
| 7 | contract → reference → twins → `… factory --feature <id> --run-id <id>` | yes, in Harbor | gates as reported; thresholds are never lowered |

Step 1 exits with code 2 on BLOCK. Its report (`intake.md` / `intake.json`) is the
compatibility evidence for `evidence/phase-e/`.

## 2. Compatibility checklist

Items marked **auto** are evaluated by `crucible intake`. Items marked **manual** need a human
or the organiser spec.

| Area | Check | How | Blocks if |
|---|---|---|---|
| Licence | LICENSE/COPYING present, SPDX guess, file sha256 | auto | missing (copyleft or unrecognised gives WARN) |
| Licence | Organisers permit packaging the repo into task images and submissions | manual | not permitted |
| Provenance | Own git checkout, commit, clean tree, remote | auto | — (WARN; tree hash used) |
| Language | Primary language is Python | auto | anything else (intel, verifier and twins are Python-only) |
| Language | Secondary languages are not core logic | auto (WARN) + manual | core logic outside Python |
| Dependencies | Manager detected (uv / poetry / pipenv / pdm / pip / PEP 621 / setuptools) | auto | profiler error |
| Dependencies | Lockfile or pins exist, so the build is reproducible | auto | — (WARN: pin before baseline) |
| Dependencies | Installable without credentials or private indexes | manual (step 3 proves it) | needs a private index |
| Tests | pytest (or unittest) detected, test paths exist | auto | none found |
| Tests | Pytest plugins installable offline | auto (WARN) | — |
| Tests | Baseline: 3 offline Docker runs, stable / flaky / failing classified | step 3 | unexplained failures |
| Environment | No network calls in source | auto (heuristic) | — (WARN: verifier is offline) |
| Environment | No external services (Postgres / MySQL / Redis / Mongo) | auto (heuristic) | — (WARN: needs a compose sidecar, not yet supported) |
| Environment | Files over 5 MB | auto | — (WARN) |
| Security | No committed secrets (Anthropic / OpenAI / GitHub / AWS keys, private keys) | auto (regex) | any hit |
| Harbor | Task schema matches harborx (schema 1.4 `task.toml`, `[metadata]`) | manual | spec needs fields harborx can't emit |
| Harbor | Reward format: `reward.json` with key `reward` in [0, 1] | manual | different format |
| Harbor | Agent/verifier split and patch transfer (`[[verifier.collect]]`) | manual | spec forbids a separate verifier |
| Harbor | Submission layout (dataset dir, `-n`, naming) | manual | — |
| Harbor | Version is 0.26.0 (pinned; `cli.require_pinned()`) | auto | spec requires another version |

## 3. Readiness verified now (no external repository)

| Check | Result |
|---|---|
| Harbor CLI | 0.26.0, pinned check passes |
| Docker | 29.9.3 |
| `crucible intake` on the 3 local fixtures | runs, read-only, correctly BLOCKs on the missing licence (fixtures are SYNTHETIC) |
| Discovery on fixtures it was **not** designed around (depquota, minishop) | baselines healthy (3×4 stable_pass each). **Gap found and fixed (below)** |

### Generalisation gaps found and fixed

1. **Analyser missed common state changes.** It only saw `self.x = …`. It now also counts
   `self.items[k] = …`, `del self.items[k]` and in-place calls such as
   `self.items.pop/append/update(...)`. minishop's `Cart.add` / `Cart.remove` are now
   mutators.
2. **Detectors emitted nonsense on unfamiliar shapes.**
   * "Enforce subtotal as a precondition" (D2) is now gated: the query must take a subject
     argument and there must be a gate to enforce.
   * "remove's open records" (D3) is now gated: the method name must name an entity.
3. **No path forward when detectors find fewer than 3 candidates.** `discover --manual`
   accepts labelled manual candidates. Each must carry refs that resolve to analysed
   `path:line`, all 8 criteria scored 1–5 with reasons, and an author. They are ranked with
   detected candidates, pass the same rejection rules and still need recorded human
   approval.
4. **Intake reported the parent repo's commit for a subfolder.** Fixed.

Lendlib's discovery record is byte-identical after these changes (`8bb13edd…`), so the F2
and F3 approvals and certificates stay valid. A test pins this.

**Honest expectation.** The detectors (D1–D5) were designed on one fixture. On the real
repository, expect step 4b, with manual candidates written down and labelled, to be needed
for at least some of the 3 recommendations.

## 4. Evidence preservation

* `evidence/phase-e/PRESERVED_EVIDENCE.sha256`: sha256 of all 1497 tracked evidence files at
  commit `3fb384f` (Phases B–D, including the 3 Lendlib certificates). Re-check with:
  `shasum -a 256 -c evidence/phase-e/PRESERVED_EVIDENCE.sha256`.
* `git diff HEAD -- evidence fixtures/lendlib` was empty before this work, and no history was
  rewritten.

## 5. Blockers that remain until the repository arrives

1. Organiser repository and interface spec (U-1).
2. Real independent reviewers and a policy approver in `team.toml`. Required for certification;
   this session cannot be its own independent reviewer.
3. Holdout of at least 5 valid items, and R-A regression trust. These depend on the real repo
   and stay open.
4. Non-Python repository: would BLOCK at step 1. The pipeline is Python-only today.
