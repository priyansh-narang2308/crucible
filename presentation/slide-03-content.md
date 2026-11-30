# Slide 3: Opportunity (draft)

Built by `presentation/tools/build_slide3.py` from `presentation/Crucible.pptx`. Only `ppt/slides/slide3.xml` changed. Slide 2 and every other part of the deck are byte-identical. `Template.pptx` is unchanged (SHA1 `983ed0b4…7f782`). The template's header picture and gradient bar are kept. Every element is an editable vector shape or text box.

## Text on the slide

- **Eyebrow:** OPPORTUNITY
- **Headline:** Don't just generate coding tasks. **Prove they can catch bad code.** (The second sentence is in orange.)
- **Supporting statement** (headed WHAT SETS IT APART): Crucible transforms real repositories into feature-development tasks, then challenges each task's tests with targeted incorrect implementations before Harbor evaluation.

### Workflow comparison

- **Typical pipeline** (muted): Task specification → Tests → Coding-agent evaluation
- **Crucible** (dark panel, with the subtitle "challenges every task before release"): 01 Repository → 02 Feature generation → 03 Independent tests → **04 Adversarial validation** (highlighted) → 05 Harbor evaluation

### Differentiators (inside the panel)

1. Behaviourally distinct feature tasks
2. Requirement-specific wrong twins
3. Regression checks on the repo's own tests
4. Reference solution and verifier tests isolated from the evaluated agent

### Signature illustration: "One requirement, broken on purpose"

The source line on the slide reads "Harbor task verifier · Click task M3 · Exact-match precedence".

- **Wrong twin:** skips the exact match in prefix mode.
- R1 Unique prefix resolves: Pass
- **R2 Exact match beats prefix: Caught**
- R3 Ambiguous prefix is rejected: Pass
- R4 Off by default: Pass
- **Footer:** Only R2's tests fail. No other requirement or existing click test breaks.

### USP (bottom line)

Every task is **challenged** before it is trusted.

## Where each claim comes from

| Claim | Source |
|---|---|
| The M3 twin violates R2; both failing tests are R2's; no other requirement's tests fail; no regression | `crucible/evidence/phase-f/click/M3/factory_summary.json`, twin `tw_r2_prefix_before_exact`. Its classification is `attributed`, `failing_target` lists the 2 R2 tests, and both `failing_other` and `failing_regression` are empty. |
| The R1–R4 labels | Shortened from `crucible/factory/click/M3/contract.yaml`. |
| Regression checks on the repository's own tests | The click census found 2434 stable tests, which run as pass-to-pass. The count is not shown on the slide. |
| Behaviourally distinct tasks | Cross-task check: every reference solution scores 0.0 on every other task's verifier, and the highest instruction overlap is 0.039. No number is shown on the slide. |
| Reference solution and verifier tests isolated from the evaluated agent | Each local-agent run records `ls /tests /solution` failing inside the agent container. |

## Provenance of the M3 example

- **Repository:** pallets/click at base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (8.5.1, BSD-3-Clause). The commit is recorded as `base_commit` in the factory summary.
- **Task:** `click-choice-prefix` (feature M3), approved by the project owner. The approval entry is recorded in the summary.
- **Evidence:**
  - `crucible/evidence/phase-f/click/M3/factory_summary.json`, under `steps.twins.items`, twin `tw_r2_prefix_before_exact`.
  - The twin's spec is in `crucible/factory/click/M3/twins.json`.
  - The requirements are in `crucible/factory/click/M3/contract.yaml`.
- **How it ran:** `scripts/run_phase_f.py` used `specfactory.Env.run`.
  - It applied the twin patch inside the task's Docker image (`crucible-spec-click:894cb8220d1d`), with the network off.
  - It then executed the packaged Harbor task's own verifier, `/tests/test.sh`.
  - This was **not** a `harbor run` job. Only the nop and oracle runs for M3 went through Harbor (rewards 0.0 and 1.0).
  - That is why the subtitle says "Harbor task verifier", not "Harbor execution".
- **Result:**
  - Reward 0.889, with 16 of 18 feature tests passing.
  - `failing_target` lists the two R2 tests: `test_r2_exact_match_after_normalization` and `test_r2_exact_match_beats_a_longer_choice`.
  - `failing_other` and `failing_regression` are both empty.
  - The twin is classified as `attributed`, in the discovery population.

## Wording decisions and assumptions to confirm

- **Sealed holdout is deliberately not claimed on the slide.**
  - The V2 certifier (`src/crucible/certify.py`) does seal a holdout of wrong implementations before any judging or repair, and scores it once at the end.
  - The click tasks do label their twins as discovery or holdout (M1 has 6 discovery and 5 holdout). However, the click factory evidence has no sealing step, and holdout adequacy was NOT_RUN in earlier phases (the denominator was below 5).
  - The information boundary that *is* verified for click, the reference solution and verifier tests being absent from the agent's container, is the one used instead.
  - If you want a holdout label, a safe wording is: "Held-out wrong twins, kept separate from test design".
- "Independent tests" follows your brief. It means the hidden tests are written against the requirements, not derived from the reference patch.
- The slide does not claim perfect coverage, guaranteed detection, zero leakage, multi-language support, "first", or any improvement figure.

## Checks

- Validation: `validate.py --original Template.pptx` reports "All validations PASSED!"
- Part diff: the draft differs from `Crucible.pptx` only in `slide3.xml`.
- Revision 2 changed the three approved texts, and the panel grew by 0.08 in so the wrapped fourth differentiator fits. The layout is otherwise unchanged.
- Render: Keynote PDF export, then `pdftoppm -f 3 -l 3 -r 192`, saved to `previews/slide-03.png`.
- Not yet merged into `Crucible.pptx`; that waits for your approval.
