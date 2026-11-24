# Phase F3: the spec task factory, first task (M1, response files)

**Status: M1 complete. The other four tasks are in `docs/PHASE_F4_FACTORY_ALL5.md`.** Spend $0, no model calls.

The approvals for M1, M4, M2, M3 and M6 ("Approve top 5", `human:project-owner`) are
hash-chained to discovery `82d3e28a…` in `evidence/phase-f/click/discovery/feature_approvals.jsonl`.

## The factory (`crucible.specfactory` + `scripts/run_phase_f.py factory`)

```bash
.venv/bin/python scripts/run_phase_f.py factory --repo ../click --feature M1 --jobs 4
```

Inputs live in `factory/click/<feature>/`:

* `contract.yaml`
* `instruction.md`
* `reference/` (the changed files)
* `tests/<file>.py`
* `twins.json`

The factory refuses to run without a recorded approval for the exact discovery record. It then:

1. **Validates.** Every test is named `test_r<N>_…`, each `R<N>` is in the contract, and each
   requirement has at least 2 tests.
2. **Builds patches.** The reference and every twin become a `git diff` against the base.
3. **Builds the image and runs the census.** The task image is built and click's own suite runs 3×
   with no network, giving 2434 stable pass, 0 flaky, 0 failing.
4. **Splits the tests.** It runs the feature tests at base and with the reference:
   * fail at base, pass with reference → `fail_to_pass`;
   * pass at both → guard, added to `pass_to_pass`;
   * fail with the reference → the run stops with an error.
5. **Packages** the task with `crucible.specpack`.
6. **Verifies locally:** the base must score 0.0 and the reference 1.0.
7. **Runs mutation testing:**
   * hand-written twins, classified by `attribution.classify` (attributed / collateral /
     misattributed / survived);
   * **automatic mutants** of every non-docstring line the reference adds (operator swaps and
     statement deletion; each mutant must `compile()`), classified as killed or survived, with the
     requirement whose tests killed it.
8. **Runs Harbor 0.25** nop and oracle with the organisers' exact commands.

## M1 results: `click-response-files`

| Check | Result |
|---|---|
| fail_to_pass / guard | 22 / 1 (R1 8, R2 3, R3 4, R4 4, R5 3) |
| pass_to_pass | 2434 + 1 guard |
| local base / reference | **0.0 / 1.0** |
| Harbor nop / oracle | **0.0 / 1.0** (about 18 s each) |
| twins (11; 6 discovery, 5 holdout) | **10 attributed**, 1 collateral, 0 survived, 0 invalid |
| automatic mutants | 33 valid, **32 killed (0.97)**, all killed by feature tests |

The two imperfect results:

* **The surviving mutant** changes `strerror or str(e)` to `and`. Only the *reason* text after
  `Could not read response file '<name>': ` changes, and the instruction deliberately leaves that
  text unspecified, so this mutant is equivalent under the spec.
* **The collateral twin**, `tw_r4_no_nesting`, makes file lines no longer re-processed. It also breaks
  R3's "escape inside a file" and "`--` inside a file" tests. This coupling is real behaviour, not a
  test defect.

## Defects found by the pipeline (and fixed)

1. **Mutation testing found a reference-versus-instruction mismatch.** In the first run, the CRLF twin
   and the "drop `\r` stripping" mutant both survived. Python's text-mode `open()` translates newlines
   itself, so the reference's `\r` handling was dead code. It would also have split lines on a lone
   `\r`, contradicting the instruction ("split on `\n` only").
   * Fix: the reference reads with `newline=""`.
   * New test: `test_r1_lone_cr_inside_a_line_is_kept`.
   * The instruction now states the rule explicitly.
   * Result: both mutants are now killed.
2. **One mutant compiled to invalid Python:** deleting `after_dashes = False` leaves a `nonlocal` with
   no binding, which `ast.parse` accepts but the compiler rejects. Mutants are now filtered with
   `compile()`.
3. **Click deprecates `CliRunner.isolated_filesystem`,** and click's `filterwarnings = error` setting
   turned that into test errors. The feature tests use `tmp_path` instead.
4. **A test passed at base** (`test_r2_off_by_default`, which checks the off-by-default behaviour).
   The split step made it a guard automatically, instead of a fail_to_pass test that nop would pass.

## Honest limits

* The contract, reference, tests and twins for M1 were written by this session (labelled
  `scripted`). The automatic mutants and every check are deterministic.
* Fairness check: every behaviour the tests assert is stated in `instruction.md`, including exact
  messages. This was checked by hand, not by an independent solver.

Evidence: `evidence/phase-f/click/M1/`, which contains the task package, `factory_summary.json`
(every twin and mutant) and the Harbor logs.
