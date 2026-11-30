# Slide 7: Architecture diagram of the proposed solution (draft, revision 2: four zones)

Built by `presentation/tools/build_slide_arch.py` from `presentation/Crucible.pptx`. Only `ppt/slides/slide7.xml` differs. `Template.pptx` is unchanged. The template's header picture and gradient bar are kept. Every element is an editable shape, text box or connector.

Revision 2 was approved and merged into `Crucible.pptx`; the deck with the rejected revision 1 is kept at `presentation/backups/Crucible.slide-7-rev1-rejected.pptx`. The deck before revision 1 was merged is at `presentation/backups/Crucible.before-slide-7.pptx`, and the revision 1 builder is kept in the scratchpad.

## Text on the slide

- **Eyebrow:** ARCHITECTURE DIAGRAM OF THE PROPOSED SOLUTION
- **Headline:** A modular task-generation engine with an **adversarial verification core.** (orange, matching the deck's headline style)
- **Supporting line:** Four stages, from an approved feature to an evidence-backed Harbor task.

## Zones

1. **01 Input** (light card): Repository · Dependencies · Existing tests · Approved feature (black outline).
2. **02 Generation** (light card):
   - The input splits into two parallel dashed branches, **Reference builder** and **Test builder**, labelled "isolated from each other".
   - Both join into one dark **Harbor task package**.
3. **03 Adversarial certification** (dark panel, orange border; the only orange in the diagram):
   - **Wrong twins** → **Bounded test repair**, with a dotted arrow back to the twins (the loop).
   - Repair → "freeze" → **Frozen tests**.
   - **Sealed holdout** (lock, dashed) → Frozen tests. It sits outside the loop, labelled "sealed before repair · scored once".
4. **04 Harbor** (blue zone):
   - Dashed **Agent sandbox** ("evaluated agent") → "patch only" → dark, locked **Trusted verifier** ("separate container").
   - Then **Rewards & results** → **Quality certificate**.

The flow runs package → wrong twins (bottom row), up through the loop to the frozen tests (top row), then into Harbor.

**Footer, one line:** Current limits: Python only · offline replay, no live model calls · repair, holdout and separate verifier shown on fixtures · regression check not yet tamper-proof: no task certified.

## Changes from revision 1

- No module or file names.
- No legend, band labels, tags or nested groups.
- At most four components per zone.
- Component labels are 10–10.5 pt and zone titles 12 pt (revision 1 used 8–8.5 pt and 10.5 pt).
- The scope paragraph became a single footer line.

## Accuracy

- **Every component exists in Crucible.** The limits that matter are in the footer:
  - The builders have run only on scripted offline replay, never with a live model.
  - Repair, the sealed holdout and the separate verifier container were demonstrated on fixture repositories, not on click.
  - The regression check can still be forged (R-A), so no task is CERTIFIED.
- **"Trusted verifier · separate container"** describes the Harbor 0.26 package format, demonstrated on the depquota fixture. The click tasks use Harbor 0.25, where hidden tests are absent during the agent run and copied in only for grading. The footer's "separate verifier shown on fixtures" covers this.
- **"Harbor task package"** in Generation: the click tasks were packaged from hand-authored inputs, as slides 4 and 5 already note.

## Checks

- Validation: `validate.py --original Template.pptx` reports "All validations PASSED!"
- Part diff: the draft differs from `Crucible.pptx` only in `ppt/slides/slide7.xml`.
- Evidence: `PRESERVED_EVIDENCE.sha256` reports all 1497 files OK.
- Render: Keynote PDF export, then `pdftoppm -f 7 -l 7 -r 192` (1920 × 1080), saved to `previews/slide-architecture.png`; inspected for clipping, wrapping, overlap and arrowhead visibility.
