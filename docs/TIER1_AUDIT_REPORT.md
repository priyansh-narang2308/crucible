# Crucible — first-pass code audit and Tier 1 readiness

**Date:** 2026-11-18. **Scope:** `crucible/` at commits `f1e35af`…`7722336` (seven milestone commits on top of `66fba90`).

**Labels used throughout:**
- **FIXTURE**: `fixtures/minishop`, a toy repository we wrote.
- **REAL REPO (self)**: this repository, a genuine Git repo with a src layout and `uv.lock`. It is *not* the organiser's repository.
- **SYNTHETIC**: hand-written test doubles standing in for model output.

No result in this document comes from the organiser-supplied repository, and no paid API call was made.

## 1. Code review: defects found and fixed

Every row has at least one regression test that fails on the old code and passes on the new.

| # | Area | Defect (as found) | Fix | Regression test(s) |
|---|---|---|---|---|
| 1 | Provenance | Packages recorded no commit, tree hash, lockfile hash, image identity or Harbor version | `repo.snapshot` + `repo.provenance`. Recorded in `evidence/provenance.json` and `task.toml [metadata]`. The certificate carries the provenance and the verifier image id | `test_snapshot_excludes_and_reports`, `test_certificate_carries_residuals_provenance_and_flow`, `test_src_layout_with_import_roots` |
| 2 | Packaging | `copytree(repo)` shipped whatever was on disk: `.git`, `.env`, keys, caches, build output | Snapshot from `git archive <commit>`. Credentials, caches and build artefacts are excluded and each exclusion is reported. An excluded file that kept files reference raises (never a silent drop). Dirty trees are refused unless `allow_dirty` | `test_snapshot_excludes_and_reports`, `test_snapshot_never_silently_drops_a_referenced_file`, `test_snapshot_refuses_dirty_and_nonempty_dest`, `test_snapshot_of_subdirectory_and_exec_bit` |
| 3 | `make_patch` | Deletions possible only via `extra_ops`. No rename detection. `.gitignore`d overlay files silently dropped. No check that the patch reproduces the tree | Full-tree diff (`add -A -f`, `-M`, `--binary`, `--full-index`). `deletions=` API. Exec bits and symlinks handled. Self-check: the patch is re-applied to a fresh base and must hash identically. Paths are unquoted UTF-8 and pre-checked with the judge's own path rules | `test_patch_deletes_files_and_dirs`, `test_patch_rename_is_detected`, `test_patch_binary_and_exec_bits`, `test_patch_includes_gitignored_files`, `test_patch_symlink_and_unicode_path`, `test_patch_ignores_caches_and_refuses_bad_deletion` |
| 4 | Attribution | The `min_twins` check counted every valid non-permitted twin, including **collateral** and **misattributed** ones. There was no task-level status | Only *reviewed, isolated, attributed* twins are witnesses. Collateral, misattributed and unreviewed twins are reported but never counted. `task_status`: CERTIFIED / WEAK / NOT_CERTIFIED over mandatory requirements | `test_collateral_and_misattributed_never_satisfy_minimum`, `test_unreviewed_attributed_is_not_a_witness`, `test_misattributed_twin_rejects_requirement`, `test_task_status_rules`, `test_collateral_twin_is_not_a_witness` (Docker) |
| 5 | Mutation | `ast` column offsets are UTF-8 **bytes**, but edits used `str.find` from that column, so edits were misplaced after non-ASCII text. A chained comparison re-used `left.end_col_offset` for every operator, which produced duplicate or wrong mutants | Byte-to-char offset map. Each operator is located in the gap between its own operands, with partial-token matches rejected. Mutant sources are de-duplicated | `test_unicode_source_offsets_are_exact`, `test_chained_comparison_mutates_each_operator_once`, `test_no_duplicate_mutants_and_partial_operator_not_matched` |
| 6 | Holdout | The freeze hashed `f.name`, so same-named files in different directories collided. Only hidden JSON files were hashed, not the judge or runner, and there was no image identity. `certify` **deleted the previous ledger and holdout**. A single `score` event, not resumable | The freeze covers every file under `tests/`, keyed by relative path, plus the verifier image id. Runs go in `runs/<run_id>/`, and a completed run is refused. Events: `score_started`, `score_item`, `score_completed`. Scoring is resumable after a crash and idempotent once complete | `test_freeze_hashes_relative_paths_not_names`, `test_verifier_identity_is_part_of_the_freeze`, `test_score_events_resumable_and_idempotent`, `test_completed_run_is_never_overwritten`, `test_holdout_lifecycle_and_full_counts` |
| 7 | Flow policy | `crucible.flow` existed but was never called on the certification path | `certify` builds the repair packet through `flow.assemble` against the sealed holdout (distinguishing lines only, via `SealedSet.from_texts`). Survivors that would leak are withheld and listed. The agent-visible package is leak-scanned, and any hit is a task blocker. All LLM roles go through `assemble` | `test_sealed_lines_only_flag_distinguishing_content`, `test_certificate_carries_residuals_provenance_and_flow`, `test_pipeline_generates_inputs_and_test_author_never_sees_reference`, `test_roles_cannot_receive_forbidden_kinds` |
| 8 | Output dirs | `build_task` ran `shutil.rmtree(out)` on any path | `prepare_output_dir` refuses `/`, top-level paths, `$HOME`, the working directory and their ancestors, and any path overlapping the source repo. It replaces only empty dirs or dirs carrying its own marker | `test_output_dir_refusals`, `test_output_dir_replaces_only_marked` |
| 9 | Labels | `crucible.fixture=1` was applied to every image and container, including production | `judgerun.labels(kind)`. `crucible.kind` is on everything; `crucible.fixture=1` only on genuine fixtures | `test_fixture_label_only_on_fixtures` |
| 10a | Verifier | Untrusted output was collected in an unbounded `stdout=PIPE` in judge memory | Output goes to a root-created `O_EXCL` file, capped by `RLIMIT_FSIZE`. The judge reads only the last 4 KB | exercised by every Docker judge test (31 security + 2 E2E) |
| 10b | Verifier | `main` was not fail-closed: an exception could leave no reward or a stale one | `main` wraps `_main`. Any exception writes `reward 0, judge_error 1` and exits non-zero. Aggregation checks counts against the frozen suite and requires integer reward fields | `test_main_fails_closed`, `test_judge_error_is_invalid` |
| 10c | Verifier | JUnit edge cases: truncated reports, `tests=` count mismatches, nameless testcases and pytest internal or usage errors were not distinguished | Pure `parse_junit`. Truncated or mismatched reports count as tamper. rc ∉ {0,1} or a timeout is an error. Missing ids fail and are listed | `test_junit_*` (6 tests) |
| 10d | Verifier | The regression-forgery residual (R-A) was documented only in doc 16 | Every `crucible_result.json` and every certificate lists the residuals (`crucible.residuals`) | `test_certificate_carries_residuals_provenance_and_flow`, `test_report_from_fixture_certificate` |

**Defects found while implementing (also fixed and tested):**

| # | Defect | How it surfaced | Fix |
|---|---|---|---|
| 11 | The snapshot's credential-content scan excluded our own `test_repo_and_patch.py`, because it contained a literal fake PEM header. The exclusion was *reported*, not silent | The REAL REPO (self) baseline found 69 tests instead of 84 | The fixture string is now built at runtime. The self test now asserts there are no exclusions. **Risk for real repos:** test fixtures holding fake keys will be excluded and reported, and need `allow_excluded` |
| 12 | The baseline image lacked `git`, which the agent and verifier images install. 11 tests failed only in the baseline (an environment failure) | REAL REPO (self) baseline | One shared `SYSTEM_SETUP` layer for all three images. Result: 84/84 stable passes ×3 |
| 13 | The profiler classified plain-pytest repos with no pytest config as `unittest`, which skipped the baseline | E2E CLI test | Detection now requires TestCase usage and no pytest markers |
| 14 | `make_patch` quoted non-ASCII paths, which the judge's path check rejects. A reference touching `données.py` would have been rejected | Code reading after the patch rewrite | `core.quotePath=false`, plus a generation-time check with `judge.check_patch_paths` |
| 15 | The runner and launcher appended only the work root, so src-layout repos were unimportable in the verifier | P1 design (see `test_src_layout_without_import_roots_fails`) | `import_roots.json` is fixed at packaging time and appended by both untrusted entry points |

## 2. Test matrix

Run on 2026-11-18 (macOS host, Docker, Harbor 0.26.0). JUnit reports are in `build/evidence/matrix/` (git-ignored).

| Suite | Label | Tests | Pass | Fail | Notes |
|---|---|---|---|---|---|
| Unit (`tests/unit`) | pure | 95 | 95 | 0 | No Docker or network |
| Security (`tests/security`) | FIXTURE | 34 | 34 | 0 | 23 verifier attacks, 8 certification (incl. new witness/run/flow checks), 3 src-layout + dependency tests through the real verifier image. The A10b/A10c tests still *assert* that forgery succeeds: residual R-A |
| Harbor (`tests/harbor`) | FIXTURE | 9 | 9 | 0 | H1–H8 plus the H8 control on Harbor 0.26.0. The package has no dependency layer (see §3) |
| Real repo (`tests/realrepo`) | REAL REPO (self) | 3 | 3 | 0 | Snapshot with zero exclusions; uv profile; 3× Docker baseline: 84/84 stable pass, 0 flaky |
| End-to-end (`tests/e2e`) | FIXTURE | 2 | 2 | 0 | CLI: profile+baseline → package → review → certify → report. Result **WEAK** (expected) |

**Failure classification for this audit's runs:**

| Failure | Class | Resolution |
|---|---|---|
| First Harbor run: 9 setup errors, `OutputDirError` on `build/harbor/tasks/minishop` | **Expected behaviour of the new guard** (environment: stale build output from pre-marker code) | The guard refused to delete an unmarked directory. We inspected it (our own earlier package), removed it by hand and re-ran: 9/9 pass |
| Self baseline: 69 tests instead of 84 | **Code** (a test fixture tripped the credential scanner; the exclusion was reported) | §1 row 11 |
| Self baseline: 11 stable failures | **Environment** (baseline image lacked git) | §1 row 12 |
| E2E: `package` exit 2, baseline skipped | **Code** (profiler misdetected unittest) | §1 row 13 |
| `test_mutants_only_touch_added_lines…` after the mutate rewrite | **Code** (test pinned the old description text) | Assertion updated to the new description |
| `test_pipeline…` first run | **Code** (test assertion matched the template text) | Assertion now checks private scenario ids |
| Regression-layer JUnit forgery (A10b/A10c) | **Expected documented residual** (R-A) | Listed in every certificate |

No infrastructure failures occurred in the final runs.

## 3. What is executed and what is not

| Component | Status |
|---|---|
| Snapshot, provenance, patch, output-dir safety, labels | Executed: unit tests, plus FIXTURE and REAL REPO (self) |
| Profiler (static) | Executed on 4 synthetic layouts, the FIXTURE and REAL REPO (self) |
| Profiler baseline (Docker ×3, no network) | Executed: FIXTURE (4/4 stable) and REAL REPO (self), 84/84 stable on `tests/unit` |
| Dependency-only install, import roots | Executed through the real verifier image (FIXTURE in a src layout, with `pyyaml` installed in both images) |
| Certification (twins, discovery, sealed holdout, attribution, task status) | Executed on the FIXTURE through the Docker verifier: **WEAK** (review not independent; R2 and R3 have 1 witness each) |
| Harbor 0.26.0 trials (H1–H8) | See §2. The fixture package was built *without* `requirements.crucible.txt`. **A Harbor trial of a package with requirements and import roots has not been run** |
| LLM roles, pipeline, cost ledger, replay | Executed only against SYNTHETIC scripted doubles and a fake SDK client. **No live model call has been made**, and there is no `budget.toml` |
| Human review recording | Executed (hash chain, fold, twin reviews, adjudications, tamper detection) |
| Doc 17 baseline experiment | **Not run** (needs a budget, the organiser repo, seeds and acceptance examples) |
| P3 end-to-end on the organiser repo | **Blocked** (repo not available) |

## 4. Remaining blockers

1. **P3 — organiser repository not available.** Every result is FIXTURE or REAL REPO (self). Residual R-G stays open until the security suite is re-run on the supplied repo.
2. **No API budget.** `budget.toml` (with `max_usd` and per-model prices) must be written by the team. Until then `crucible generate` refuses to run, the LLM roles are unexecuted, and doc 17 cannot start.
3. **No independent reviewer.** By rule (doc 15 §4) every requirement is capped at WEAK, so no task can be CERTIFIED. A reviewer who did not author the contract must record verdicts and twin reviews with `crucible review --independent`.
4. **Witness count on the FIXTURE.** R2 and R3 have one attributed twin each (2 required). This is a fixture-content gap, not a code gap.
5. **Residual R-A (high).** Targeted JUnit forgery of the regression layer still succeeds (A10b/A10c). It is visible in every certificate. The fix is a judge-separated regression form (Tier 2).
6. **Residual R-B (medium).** DNS and ICMP are still open in Harbor's no-network sidecar.
7. **Environment coverage.** Poetry, Pipenv and PDM installs use declared specs (no lock export), so they are not reproducible. C extensions and service-dependent test suites (docker-compose) are detected but unsupported. Repos needing pytest plugins are flagged, because the verifier disables plugin autoload.
8. **Unverified:** a live `anthropic` SDK call through `AnthropicProvider` (tested only with a fake client), and a Harbor trial of a package with dependencies.

## 5. Updated implementation plan

| Step | Work | Gate to start | Done when |
|---|---|---|---|
| T1.1 | Write `budget.toml` (team-set `max_usd` and prices from the provider's price page) | — | `crucible generate` runs one live seed under the cap; the ledger shows the cost |
| T1.2 | Harbor H-suite on a package **with** requirements and import roots (REAL REPO (self) or a small public repo, with permission to download) | — | H1–H8 equivalents pass with the dependency layer |
| T1.3 | Run P3 on the organiser repo: `profile --baseline` → `generate` (or human-authored contract) → `package` → independent `review` → `certify` → `report` | Organiser repo, T1.1 | Certificate on the supplied repo, any status, reported as-is |
| T1.4 | Re-run `tests/security` against the supplied repo's packaged verifier (closes R-G for that repo) | T1.3 package | All attacks still denied, or new residuals documented |
| T1.5 | Independent review of contracts and twins; add twins until each requirement has ≥ 2 witnesses | Reviewer available | Requirements reach CERTIFIED, or stay WEAK with reasons |
| T1.6 | Doc 17 pre-registration records (`experiment/PREREG.jsonl`), then the B1/B2/Crucible arms | T1.1, seeds and acceptance examples hashed | Results table with intention-to-treat accounting |
| T2.1 | Close R-A: judge-separated regression observations | — | A10b/A10c denied |
| T2.2 | Lock export for Poetry/PDM; DNS-less verifier (R-B) | — | Reproducible installs; R-B closed |

## 6. Disclosure

- The code changes, tests and this report were produced with an AI coding assistant (Claude) working in this repository. Commits carry no AI co-author trailer, at the team's request. The team should state AI use as the hackathon's AI-disclosure rules require.
- Manual corrections: the fixture test's fake PEM string was rewritten so the scanner would not flag it (§1 row 11). No generated output was hand-edited, because there is none: no LLM role has run.
