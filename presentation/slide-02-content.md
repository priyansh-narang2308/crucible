# Slide 02: Brief about the Idea (final text)

Built by `tools/build_slide2.py` from `Template.pptx`. Only `ppt/slides/slide2.xml` changes.
Fonts: League Spartan (Bold, SemiBold, Regular), the template's own family.

## Eyebrow (the template's slide title, restyled)
Brief about the Idea

## Headline
Turning real codebases into **trustworthy** coding challenges.
(*trustworthy* is in the template's orange.)

## Right column
**What it is:** Crucible transforms existing software repositories into realistic, versioned
feature-development tasks for evaluating AI coding agents.

**Why it matters:** A benchmark is only as credible as its verification. Weak tests can allow
incorrect implementations to pass.

## Diagram: Existing codebase → Crucible → Harbor-ready task

**Existing codebase:** A real open-source repository and its test suite.

**Crucible** (subtitle: builds the task, then attacks it)
1. **Understand the repository:** Reads the code and its test suite; candidate features are
   scored for a person to approve.
2. **Build the feature task:** Requirements, agent instruction, reference implementation and
   hidden tests.
3. **Challenge its tests** (highlighted): Targeted wrong implementations and code mutations test
   whether each requirement is actually enforced.

**Harbor-ready task:** Instruction · Hidden tests · Reference solution · **Validation evidence**
(highlighted). Footer: Run and scored by Harbor.

## Differentiator
Generate the task. **Challenge its tests.** Evaluate it through Harbor.

## Sources for the claims
- Stage 01: `crucible/docs/PHASE_F2_DISCOVERY.md` (candidates scored on 8 criteria, approved by a person).
- Stage 03: `crucible/docs/PHASE_F3_FACTORY_M1.md`, `PHASE_F4_FACTORY_ALL5.md` (twins per requirement,
  automatic mutants).

Experimental results are not on this slide; they go on a dedicated later slide.
