# Slide 6: Wireframes of the proposed solution (draft)

Built by `presentation/tools/build_slide6.py` from `presentation/slide-05-draft.pptx`, so it carries slides 2–5. Only `ppt/slides/slide6.xml` changed. `Template.pptx` is unchanged (SHA1 `983ed0b4…7f782`). The template's header picture and gradient bar are kept. Every interface element (windows, tables, tags, stepper, icons, connectors) is an editable shape or text box; nothing is a screenshot.

**This is a proposed interface.** The slide says so in an orange tag at the top right: "Proposed interface · populated with real Crucible data". The existing `crucible/ui` is a read-only evidence viewer (overview, task, agents and cross-task pages); the Workbench shown here, with repository selection and a "Run pipeline" button, is the proposal. Every number shown comes from real evidence files, listed below.

## Text on the slide

- **Eyebrow:** WIREFRAMES OF THE PROPOSED SOLUTION
- **Headline:** One workspace. **Complete control** over the coding-task lifecycle. ("Complete control" is orange.)
- **Supporting line:** Trigger generation, inspect task packages, challenge test quality and explore Harbor evaluation results.

## The four components (user journey 1 → 2 → 3, blue connectors)

### 1. Crucible Workbench (largest window)

- **Sidebar:** repository selector (pallets/click, 8.5.1 · cf19179e); navigation Overview · Discovery · Tasks (5) · Harbor runs · Certificates; "Run pipeline" button.
- **Profile strip:** Language Python · Stable tests 2,434 · Flaky 0 · Intake 16 checks pass, 1 warning.
- **Pipeline stepper for M3:** Profile ✓ Contract ✓ Package ✓ Verify ✓ Twins ✓ Mutants ✓ Harbor ✓ Certify ○ "not run".
- **Task table** (M3 selected):

| Task | F2P tests | Twins attributed / total | Mutation | Oracle / Nop | Certificate |
|---|---|---|---|---|---|
| M1 click-response-files | 23 | 10 / 11 | 0.97 | 1.0 / 0.0 | NOT RUN |
| M2 click-duration-type | 23 | 10 / 11 | 1.00 | 1.0 / 0.0 | NOT RUN |
| M3 click-choice-prefix | 18 | 8 / 11 | 1.00 | 1.0 / 0.0 | NOT RUN |
| M4 click-option-conflicts | 19 | 7 / 11 | 1.00 | 1.0 / 0.0 | NOT RUN |
| M6 click-sensitive-options | 15 | 10 / 11 | 1.00 | 1.0 / 0.0 | NOT RUN |

- **Feature opportunities:** Detectors D1–D5: 0 candidates · Manual fallback: 5 approved · owner.
- **Recent executions:** harbor run · M3 oracle: 1.0 · 13.0 s · gemma4:e2b · M3 agent: 0.0.

### 2. Task inspector (click-choice-prefix · M3)

- Title: Unique-prefix matching for click.Choice (allow_prefix).
- Meta: reference `src/click/types.py` · hidden tests 18 F2P + 2,434 P2P · base 0.0 · ref 1.0.
- Requirement table:

| Req | Acceptance criterion (shortened) | Tests | Discovery twins | Holdout twins |
|---|---|---|---|---|
| R1 | Unique prefix returns the original choice | 7 | 1 attr. | 1 coll. |
| R2 | Exact match beats prefix matches | 2 | 1 attr. | 1 attr. |
| R3 | Ambiguous prefix fails with exact error | 5 | 3 attr. | 1 attr. |
| R4 | Off by default; help output unchanged | 4 | 1 coll. | 1 attr. · 1 coll. |

- Footer: Mutants 10/10 killed · 0 twins survived · attr. = only target tests fail · coll. = others fail too.

### 3. Harbor evaluation & certificate

- **Left, Harbor trials · M3 (click, Harbor 0.25.0):** Oracle 1.0 PASS · Nop 0.0 PASS · Agent 0.0 (gemma4:e2b) · F2P 0/18 · P2P broken 0 · exit 0. Collected artifacts: trajectory.json · grading.json · trial_result.json.
- **Right, Certificate · depquota (tagged FIXTURE):** Status NOT_RUN · 18 gates: 14 PASS · 3 WEAK · 1 NOT_RUN.
  - Why not certified: regression_trust (R-A open) · holdout_adequacy (3 < 5 valid) · review_independence (no human reviewer).
  - PASS: separate verifier · reward validity · regrade.

The certificate is deliberately a fixture's: the click tasks have no certificate yet, which the Workbench shows as "NOT RUN". The FIXTURE tag keeps the two apart.

### CLI strip

Real subcommands from `crucible/src/crucible/cli.py` (`crucible = "crucible.cli:main"` in `pyproject.toml`). Arguments are abbreviated with `…`; nothing is invented.

```
$ crucible intake <repo>                  $ crucible harbor-check --task <task> …
$ crucible profile <repo> --baseline      $ crucible certify --task … --mutate …
$ crucible package --repo … --contract …  $ crucible report --cert … --out …
```

`crucible generate` exists too but is left off: without `--replay` it calls a paid model, which has never been run.

## Sources

| Shown | Source |
|---|---|
| Task table, stepper, inspector metadata | `crucible/evidence/phase-f/click/M*/factory_summary.json` (`census`, `split`, `verify`, `twins`, `mutants`, `harbor_nop`, `harbor_oracle`) |
| Per-requirement test counts | `steps.split.per_requirement` for M3 |
| Discovery / holdout twins per requirement | `steps.twins.items[].population` and `.classification` for M3 |
| Acceptance criteria (shortened) | `crucible/factory/click/M3/contract.yaml` |
| Intake 16 PASS / 1 WARN | `crucible/evidence/phase-f/click/intake.json` (the warning is "organiser task-interface spec") |
| Detectors 0 candidates; 5 approved | phase F discovery evidence; `approval` entries ("Approve top 5") |
| Agent run | `crucible/evidence/phase-f/click/agents/results.json` and `gemma4_e2b/M3/` |
| Certificate and gates | `crucible/evidence/phase-c/harbor-run/clean-dabb99fb7e9b/certify/clean-dabb99fb7e9b/certificate.json` (label "SYNTHETIC FIXTURE") |

## Not claimed

- No certified task, no task count, no benchmark accuracy.
- No successful live-model run; the only agent shown scored 0.0.
- The slide does not claim that the Workbench, its repository selector or its "Run pipeline" button exist today. They are the proposed interface.
- The certificate panel is not a click certificate.

## Checks

- Validation: `validate.py --original Template.pptx` reports "All validations PASSED!"
- Part diff: the draft differs from `slide-05-draft.pptx` only in `ppt/slides/slide6.xml`.
- Evidence: `PRESERVED_EVIDENCE.sha256` reports all 1497 files OK.
- Render: Keynote PDF export, then `pdftoppm -f 6 -l 6 -r 192` (1920 × 1080), saved to `previews/slide-06.png`; inspected for clipping, wrapping and overlap.
- Fonts: League Spartan, as on slides 2–5, and Menlo for code. PowerPoint on Windows will substitute another monospace font for Menlo.
- Smallest text: 5.5 pt column headings and tag labels; data rows are 7 pt.
- `Crucible.pptx` still holds only slide 2. Slides 3–6 will be merged into it on approval.
