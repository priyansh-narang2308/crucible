# Phase E readiness: preparation for the organiser repository

**Status: waiting for the official repository and task-interface spec.** Nothing external
was downloaded, nothing was spent ($0), F4 was not built, and the PPT and frontend were not
touched. All existing commits and evidence are preserved; see *Evidence preservation*.

## 1. Exact intake commands for the organiser repository

Replace `ORG` with the folder name of the repository. Every command runs from
`Developer/innodata/crucible`. Steps 1–4 produce the compatibility report and the top-3
recommendation. **Nothing after step 4 runs until the human approves one candidate.**

```bash
# 0. Place the repository (do not modify it) and record exactly what was received
REPO=../ORG                     # e.g. Developer/innodata/ORG, outside crucible/
git -C $REPO rev-parse HEAD; git -C $REPO status --porcelain | head; git -C $REPO remote -v
mkdir -p build/phase-e/ORG evidence/phase-e/ORG

# 1. Static, offline, read-only compatibility report (exit 2 = BLOCK)
.venv/bin/crucible intake $REPO --out build/phase-e/ORG/intake
cat build/phase-e/ORG/intake/intake.md

# 2. Organiser interface spec: compare by hand with the "Harbor" rows of section 2

# 3. Test baseline: 3 offline Docker runs (stable / flaky / failing)
.venv/bin/crucible profile $REPO --baseline --runs 3 --out build/phase-e/ORG/profile.json

# 4. Analysis and candidates (AST only); baseline cached by tree hash
.venv/bin/python scripts/run_phase_d.py discover --repo $REPO
#    if fewer than 3 survive: write labelled manual candidates, then
.venv/bin/python scripts/run_phase_d.py discover --repo $REPO --manual build/phase-e/ORG/manual_candidates.json

# ---- STOP: report compatibility and the top 3 to the human; wait for approval ----

# 5. Record the approval in the human's own words
.venv/bin/python scripts/run_phase_d.py approve --repo $REPO --candidate <ID> \
    --approver human:<id> --quote "<their exact words>"

# 6. Contract, reference and twins, then the full Harbor run and certificate
.venv/bin/python scripts/run_phase_d.py factory --repo $REPO --feature <ID> --run-id org-r1
```

Notes:

* `run_phase_d.py` keeps its work in `build/phase-d/<parent-folder-name>/`.
* `factory` expects `contract_<ID>.yaml`, `variants_<ID>/reference/`, `twins_<ID>.json` and
  `review_<ID>.yaml` next to the repo folder. These are written in step 6, after approval.
* Copy the intake report and logs into `evidence/phase-e/ORG/` (redacted) once step 4 is done.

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

## 4. Evidence preservation (see also section 8)

* `evidence/phase-e/PRESERVED_EVIDENCE.sha256`: sha256 of all 1497 tracked evidence files at
  commit `3fb384f` (Phases B–D, including the 3 Lendlib certificates). Re-check with:
  `shasum -a 256 -c evidence/phase-e/PRESERVED_EVIDENCE.sha256`.
* `git diff HEAD -- evidence fixtures/lendlib` was empty before this work, and no history was
  rewritten.

## 5. Regression forgery (R-A): status after the Phase E trust-boundary attempt

The judge now writes a hidden, randomly named **shadow copy** of every plain regression test
next to the original. It runs the copy in the combined run and in its own isolated process,
and requires the original and its copy to agree in every channel. Adversarial results, in
`tests/security/test_regression_observation.py` (real verifier container):

| Attack | How it targets | Result |
|---|---|---|
| R12 | rewrites the named test's JUnit record and exits 0 in isolated runs | **DETECTED** (was a residual) |
| R13 | patches pytest's report for the test **named** `test_remove` | **DETECTED** (was a residual) |
| R14 | patches pytest's report for any test whose **source** contains `.remove(` | **STILL SUCCEEDS**: open residual |
| R0–R11 | earlier record, exit, config and runner attacks | still detected (unchanged) |

This is not a sound fix. Any in-process scheme can be followed by a forgery keyed on test
code or content. The layer therefore still reports `isolated_targetable`, the
`regression_trust` gate stays **WEAK**, and CERTIFIED stays impossible. A sound fix needs an
observation point outside every candidate process. Class-based and parametrised tests get no
shadow; they are listed per run in `regression.shadows.uncovered`.

## 6. Team registry and policy approval (verified, nothing invented)

* `team.toml` holds only placeholders: `UNASSIGNED-1/2/3`. Every one is refused as a reviewer,
  adjudicator and policy approver. Models and sessions are refused as non-human.
* `policy_approvals.jsonl` has no entries, so the `policy_review` gate is WEAK for policy
  content `7f2c5528451e`.
* The authorship of the Lendlib F2/F3 contracts was recorded as fact (author:
  `agent:claude-opus-5-5-session`). No reviewer, approver or approval was added.
* **To unblock:** real team members replace the placeholders, giving each a real id, the
  `contract_reviewer`, `adjudicator` and `policy_approver` roles, and someone who is not a
  contract author. Then one of them runs `crucible policy-approve`.

## 7. Blockers that remain until the repository arrives

1. Organiser repository and interface spec (U-1).
2. Real independent reviewers and a policy approver in `team.toml`. Required for certification;
   this session cannot be its own independent reviewer.
3. Holdout of at least 5 valid items (depends on the real repo). R-A stays open (R14), so the
   ceiling stays WEAK.
4. Non-Python repository: would BLOCK at step 1. The pipeline is Python-only today.

## 8. Final readiness record

| Item | Value |
|---|---|
| Source commit tested | `f0b206f52418df0396433e5016223a1fd646c387` (working tree clean before **and** after the run) |
| Source tree sha256 | `51f05a716b44b7906a0b41934401b8b5c3087e21d8690ea11216e9feb9974c2c` |
| Harbor / Docker | 0.26.0 / 29.9.3 |
| Evidence run | `evidence/phase-c/runs/f0b206f52418/`: raw `pytest.log` and JUnit per suite, `summary.json` provenance |
| Result | **363 / 367 passed**. The 4 failures are the C11 "public/allowlist opens egress" checks, because **the host was offline** (`ENVIRONMENT_NOTE.md` in the run dir). Everything else, including all 39 security attacks, passed |
| Security attacks | R0–R13 defended (R12/R13 newly **detected**); R14 **succeeds** (open residual, counted as such) |
| Certification ceiling | **WEAK** (R-A/R14 open, placeholder team, no policy approval). Not lowered |
| Evidence integrity | `shasum -a 256 -c evidence/phase-e/PRESERVED_EVIDENCE.sha256`: **1497/1497 OK** |
| Invalid attempt | Docker Desktop stopped mid-run, so all Docker suites skipped. Moved to `build/phase-e/invalid-runs/` and not counted |

To close the 4 offline failures once the host is online (writes a new immutable run dir for
the new commit):

```bash
.venv/bin/python scripts/run_phase_c_suites.py --only 11-harbor-integration
```

**Closed (same day, DNS working):** suite 11 re-run on clean commit `23f138c199a6`
(source tree sha256 `804161719ddb…`; working tree clean before and after):
**54/54 passed**, including the 4 C11 egress checks. Evidence:
`evidence/phase-c/runs/23f138c199a6/`. The cause of the earlier failures was the network's DNS
servers not answering, not the code. Combined result across both runs: **367/367**.
