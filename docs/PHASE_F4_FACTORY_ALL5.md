# Phase F4: all five approved click tasks

**Status: complete.** Five spec-format feature tasks on click 8.5.1
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, BSD-3-Clause). Spend $0, no model calls.

Every task went through the same factory as M1 (`docs/PHASE_F3_FACTORY_M1.md`). The approvals
("Approve top 5", `human:project-owner`) are hash-chained to discovery `82d3e28a…`.

## Results

| Task | Feature | F2P | P2P | Harbor nop / oracle | Twins attributed | Mutants killed |
|---|---|---|---|---|---|---|
| M1 `click-response-files` | `@file` response files | 22 (+1 guard) | 2435 | 0.0 / 1.0 | 10/11 | 32/33 (0.97) |
| M4 `click-option-conflicts` | `Option(conflicts_with=...)` | 19 | 2434 | 0.0 / 1.0 | 7/11 | 23/23 |
| M2 `click-duration-type` | `click.Duration` → `timedelta` | 23 | 2434 | 0.0 / 1.0 | 10/11 | 26/26 |
| M3 `click-choice-prefix` | `Choice(allow_prefix=True)` | 18 | 2434 | 0.0 / 1.0 | 8/11 | 10/10 |
| M6 `click-sensitive-options` | `Option(sensitive=True)` | 15 | 2434 | 0.0 / 1.0 | 10/11 | 19/19 |

Every task also scores 0.0 at base and 1.0 with the reference in the local verifier. P2P is
click's own suite: 2434 tests that pass in all 3 census runs (0 flaky), plus M1's guard test.

* **No twin survived** and none is misattributed, in any task. Every collateral twin also
  breaks a test of another requirement, or one of click's own tests. These are real couplings:
  * M2: "ms read as microseconds" also breaks the R3 bound tests, which use `ms` values.
  * M3 and M6: two twins break only click's existing `test_info_dict`, which is a P2P guard.
  * M4: R2 and R3 cannot be observed unless the R1 conflict error works.
* **Mutants:** 110 of 111 automatic mutants are killed across the five tasks. The one survivor
  (M1) is equivalent under the spec. One M6 mutant (`and` → `or` in the prompt default check)
  is killed only by click's own prompt tests, which protect non-sensitive options.

## Cross-task distinctness (`scripts/cross_task_check.py`)

Every task's reference solution was graded by every **other** task's verifier, giving 20 runs
in Docker with no network.

* **All 20 rewards are 0.0.** In every run, 0 F2P tests passed and 0 P2P tests broke. No solution
  satisfies another task's tests.
* **Instruction overlap:** the highest Jaccard similarity of word 5-grams between any two
  instructions is **0.039**.
* **No F2P test is shared** by any two tasks.
* **Shared code:** some tasks edit the same file, but their changes do not overlap:
  * M1/M4 both touch `Command` (expansion in `main` vs a check in `parse_args`);
  * M4/M6 both touch `Option.__init__` (one new keyword each);
  * M2/M3/M4 all touch `types.py` (a new type, `Choice`, and a TypedDict key).

Result: `evidence/phase-f/click/cross_task.json`.

## Defects found by the pipeline (and fixed)

1. **Parametrised tests.** M2's first run failed: the factory lists tests as plain function names,
   so the ids of parametrised tests (`test_x[case]`, with escaped unicode) never matched.
   * The factory now rejects `pytest.mark.parametrize` explicitly.
   * M2's two parametrised tests became named tests that loop over their cases (41 → 23 tests,
     same cases).
2. **A twin labelled with the wrong requirement.** In M3, "first prefix match taken even when
   ambiguous" was labelled R1. The factory classified it **misattributed**: only R3 (ambiguity)
   tests killed it. The label was the error, so it was corrected to R3, with the note recorded in
   the twin's rationale.
3. **A test gap found by a surviving mutant.** In M4, deleting the "unknown name shown as
   written in help" branch survived. The instruction promised that behaviour, but no test
   checked it. Added `test_r4_help_shows_unknown_name_as_written`; the mutant is now killed.
4. **Backward compatibility of info dicts.** Click's own `test_info_dict` pins the exact info dicts
   of `Choice` and `Option`. So M3's `allow_prefix` and M6's `sensitive` keys appear **only
   when enabled**, and the instructions say so.
5. **YAML quoting.** A contract value containing `": "` failed to parse; contract values are now
   quoted.

## Fairness

Every behaviour the tests assert is stated in the task's `instruction.md`, including exact
messages and orderings. Where a message comes from existing click behaviour, the instruction
names the public method that produces it, with examples:
* M4 uses `get_error_hint`, which gives `'[PATH]'` for an optional argument and `'--color'`
  for a boolean flag;
* M3 keeps click's existing invalid-choice message.

This was checked by hand, not by an independent solver. The contracts, references, tests and
twins were written by this session (labelled `scripted`). Mutants and all checks are
deterministic.

## Reproduce

```bash
.venv/bin/python scripts/run_phase_f.py factory --repo ../click --feature M2 --jobs 3
python3 scripts/collect_evidence.py M2
.venv/bin/python scripts/cross_task_check.py --jobs 4
```

Evidence for each task is in `evidence/phase-f/click/<M>/`: the task package, `factory_summary.json`
(every twin and mutant), the factory log and the Harbor nop/oracle logs. All of it is redacted.
`collect_evidence.py` reproduces M1's existing evidence byte for byte.
