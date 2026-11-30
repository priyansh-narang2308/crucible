# Slide 5: Architecture and end-to-end flow (draft, revision 2: four zones)

Built by `presentation/tools/build_slide5.py` from `presentation/slide-04-draft.pptx`, so it carries the approved slides 2–4. Only `ppt/slides/slide5.xml` changed. `Template.pptx` is unchanged (SHA1 `983ed0b4…7f782`). The template's header picture and gradient bar are kept. Every element is an editable shape, text box or connector.

## Text on the slide

- **Eyebrow:** ARCHITECTURE AND END-TO-END FLOW
- **Headline:** From repository to **evidence-backed** coding benchmark.
- **Supporting line:** An integrated pipeline that generates, challenges and evaluates feature-development tasks through Harbor.

### Zones (left to right; one solid flow line along the bottom row)

1. **01 Repository Intelligence** (light card)
   - Intake ● → Profiling ● → Feature discovery ● → (human review) → **Approved contract** ● (orange border)
2. **02 Independent Task Construction** (light card)
   - The contract splits into two dashed trust-boundary boxes, which never connect to each other:
     - **A · Reference Builder** ◇: public contract only · no hidden tests
     - **B · Test Builder** ◇: feature + negative tests · regression guard · no reference code
   - Both merge into **Task assembly** ●.
3. **03 Adversarial Certification** (dark panel, orange border; strongest emphasis)
   - Loop: **Wrong twins + mutants** ● → **Test execution** ● → **Attribution** ● → **Bounded repair** ○ → dotted "revalidate" back to the twins.
   - Then **Freeze tests** ○ → **Sealed holdout** ○ (lock, dashed boundary).
   - Output: **Evidence → certification decision** (no marker: it is the decision step, not a claim about its result).
4. **04 Harbor Execution & Evidence** (blue zone tagged HARBOR)
   - Dashed **Evaluated agent** boundary, "instruction + repo only", with Oracle ● · Nop ● · Agent ●.
   - A **patch only** arrow leads to the dark, locked **Trusted verifier**: hidden tests → reward ● · separate container ○.
   - Outputs: **Rewards** ● · **Regrading** ○ · **Certificate** ○.

**Legend:** Data flow · Feedback (orange dotted) · Trust boundary (dashed) | ● Ran on Pallets/Click 8.5.1 · ○ Fixture repositories only · ◇ Offline replay only, no model called.

## Evidence markers are per component, never per zone

Each zone mixes statuses, so no zone is shown as verified as a whole. This is the main correction from revision 1, where a single hollow marker stood for both fixture-only and replay-only work.

| Component | Marker | What ran, and where | Source |
|---|---|---|---|
| Intake, Profiling | ● | `intel.py` (Python AST model) and `profile.py` (Docker census, 2434 stable tests) on click at `cf19179e…` | `evidence/phase-f/click/` |
| Feature discovery | ● | Ran on click; detectors D1–D5 found **0** candidates, so the five tasks came from labelled manual candidates. The slide does not claim automatic discovery succeeded. | `discover.py`, phase F report |
| Approved contract | ● | The project owner approved the top 5 click candidates. | `factory_summary.json` approval entries |
| A / B builders | ◇ | `flow.py` role isolation and `roles.py`/`llm.py` are tested only with replayed scripted answers. **No model has been called.** The click tasks were authored offline (`model_calls: 0`). | `flow.py`, `docs/PHASE_B_CORRECTNESS_CLOSURE_REPORT.md` |
| Task assembly | ● | `specfactory` validated and packaged all five click tasks. | `factory_summary.json` |
| Wrong twins + mutants, Test execution, Attribution | ● | Ran on every click task, through the packaged task's `/tests/test.sh` in Docker with the network off (`specfactory.Env.run`), not via `harbor run`. Example: M3 twin `tw_r2_prefix_before_exact` is attributed (reward 0.889; only the two R2 tests fail). | `evidence/phase-f/click/*/factory_summary.json` |
| Bounded repair | ○ | `repair.py` (at most 3 iterations). Offline replay on minishop (Phase B); one Harbor-backed iteration on lendlib (Phase D). Not on click. | `docs/PHASE_D_RESULTS.md` |
| Freeze tests, Sealed holdout | ○ | `holdout.py` ledger enforces seal < repair < freeze < score. Fixtures only; holdout adequacy was NOT_RUN (fewer than 5 valid items). | `holdout.py`, `certify.py` |
| Oracle, Nop | ● | Harbor 0.25.0 on every click task: oracle 1.0, nop 0.0. | phase F evidence |
| Agent | ● | Local Gemma agent runs on the click tasks through Harbor; all scored 0.0. The run records `/tests` and `/solution` absent from the agent container. | `docs/PHASE_F5_LOCAL_AGENTS.md` |
| Verifier: hidden tests → reward | ● | Click's `specpack` (Harbor 0.25, the organisers' interface): tests copied in only after the agent run; `test.sh` restores the pristine test tree before grading. | `src/crucible/specpack.py` |
| Verifier: separate container | ○ | `package.py` Harbor 0.26 format with `[[verifier.collect]]` patch transfer into a separate verifier container. Shown on the depquota fixture (Phase C) only. Click's tasks do **not** use a separate container. | `docs/HARBOR_EXECUTION_AND_REGRADING.md` |
| Rewards | ● | The click Harbor rewards above. | phase F evidence |
| Regrading | ○ | `harbor job regrade` on the depquota fixture only. | `docs/HARBOR_EXECUTION_AND_REGRADING.md` |
| Certificate | ○ | `certify.py` certificates exist for fixtures only, as NOT_CERTIFIED or NOT_RUN. Click tasks have factory evidence summaries instead. | `certify.py` |

## Not claimed

- Any CERTIFIED task. `regression_trust` is WEAK on every task while R-A (regression forgery) is open, so CERTIFIED is currently unreachable. The decision box therefore carries no marker and no outcome.
- Live model generation.
- That fixture results are click results.
- That click's tasks use a separate verifier container.

## Changes in this revision

- Six narrow columns became four zones; zone 3 has the strongest emphasis (dark panel, orange border).
- Internal boxes reduced to short labels; secondary text removed except the trust-boundary notes.
- Text is larger: zone titles 11 pt, component labels 8.5 pt, legend 8 pt.
- One flow line runs along the bottom row of every zone; the evaluated agent and the trusted verifier are separate boxes joined only by "patch only".
- The legend now has three evidence states: ● click, ○ fixture only, ◇ offline replay only.

## Checks

- Validation: `validate.py --original Template.pptx` reports "All validations PASSED!"
- Part diff: the draft differs from `slide-04-draft.pptx` only in `ppt/slides/slide5.xml`.
- Evidence: `PRESERVED_EVIDENCE.sha256` reports all 1497 files OK.
- Render: Keynote PDF export, then `pdftoppm -f 5 -l 5 -r 192` (1920 × 1080), saved to `previews/slide-05.png`; inspected for clipping and overlap.
- `Crucible.pptx` still holds only slide 2. Slides 3–5 will be merged into it on approval.
