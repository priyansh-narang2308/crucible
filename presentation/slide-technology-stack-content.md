# Slide 8: Technology stack (draft)

Built by `presentation/tools/build_slide_tech.py` from `presentation/Crucible.pptx` (approved slides 2–7). Only `ppt/slides/slide8.xml` changed; it is the template's "Technologies to be used in the solution" slide. `Template.pptx` and `Crucible.pptx` are unchanged. The template's header picture and gradient bar are kept. Every element is an editable shape or text box.

## Text on the slide

- **Eyebrow:** TECHNOLOGIES USED IN THE SOLUTION
- **Headline:** A purpose-built stack for **trustworthy** coding-task evaluation. ("trustworthy" is orange.)
- **Supporting line:** Combining Python-based repository intelligence, adversarial test engineering and Harbor-powered execution.

### Pipeline row: 01 → 02 → 03 → 04 → Evidence

| # | Group | Headline technology | Line | Chips | Style |
|---|---|---|---|---|---|
| 01 | Core engineering | **Python 3.12** | The whole engine, standard library first. | uv 0.8.19 · PyYAML 6.0.3 | dark (prominent) |
| 02 | Repository intelligence | **Git + AST** | Exact-commit snapshots; facts cited to source lines. | Python ast · git | light |
| 03 | Test engineering | **pytest 8.3.3** | Deterministic validation against wrong code. | mutation · wrong twins | orange border (the one orange highlight) |
| 04 | Execution infrastructure | **Harbor 0.26.0** | Isolated trials and a separate verifier. | Docker · + Harbor 0.25.0 | blue (prominent) |
| | Evidence | | JSON certificates | | outline |

### 05 AI orchestration (dashed strip: model-agnostic, budget-gated)

- ● **Provider interface:** budget guard + cost ledger
- ● **Offline replay:** recorded responses, tested
- ● **Local test agent:** Ollama, ran on click tasks
- ○ **Live model calls:** not yet run

**Footer:** ● implemented and run · ○ not yet run · Versions from pyproject.toml, uv.lock and task Dockerfiles (python:3.12-slim). Harbor 0.25.0 runs the organiser-format click tasks. No multimodal or live LLM API is in use.

## Where each item comes from

| Item | Source |
|---|---|
| Python 3.12 | `crucible/pyproject.toml`: `requires-python = ">=3.12,<3.13"`. Task images use `python:3.12-slim@sha256:5e2bdb1b…` (`package.py` and the click task Dockerfiles). |
| PyYAML 6.0.3 | The only runtime dependency (`pyyaml>=6.0.2`), resolved to 6.0.3 in `uv.lock`. |
| uv 0.8.19 | `uv.lock`, the `uv_build` backend, and `uv --version` on the build machine. |
| Git, Python AST | `repo.py` (exact-commit snapshots through git), `intel.py` (standard-library `ast`; every fact carries a `path:line` reference). |
| pytest 8.3.3 | Pinned in the dev group (`pytest==8.3.3`) and used for Crucible's own tests. The click task containers install pytest 9.0.2 from click's own lock; the slide shows Crucible's pin. |
| Mutation, wrong twins | Built in (`mutate.py`, `twingen.py`); no third-party mutation library. |
| Harbor 0.26.0 | Pinned in the dev group (`harbor==0.26.0`); used by `package.py`, `harborx/` and `crucible harbor-check`, which ran on the fixtures. |
| Harbor 0.25.0 | A separate venv (`.venv-harbor025`, `docs/PHASE_F1_CLICK_SETUP.md`) for the organisers' task format; it ran every click task. |
| Docker | Every task environment and verifier runs in a container (Docker 29.9.3 on the build machine; the version is not shown on the slide). |
| Provider interface, budget guard | `llm.py`: `Budget`, `CostLedger`, `Provider`. No call is made unless `budget.toml` exists. |
| Offline replay | `llm.py`: `ReplayProvider` and `Cassette`; tested with recorded responses. |
| Live model calls | `AnthropicProvider` exists and imports the `anthropic` SDK lazily (not a dependency). It has **never been called**, so it is marked ○ and the slide names no vendor API. |
| Local test agent | `agents/ollama_bash.py`: a bash-loop agent on a local Ollama model (gemma4:e2b), run through Harbor on all five click tasks at $0. This is the evaluated agent, not a generation model. |

## Deliberately left out

- **Multimodal LLM APIs:** not used (Track 1).
- **Claude Code / Anthropic API as a live integration:** never called.
- **Pydantic, Typer, Click as a framework:** not dependencies. The CLI uses `argparse`; click is the *target repository*, not part of the stack.
- **The React + Vite evidence viewer in `crucible/ui`:** it exists, but it is a viewer, not part of the engine. I left it off to keep the slide focused; it can go into the Evidence box if you want.

## Logos

The tiles (Py, git, AST, pt, ≠, H, D) are editable monograms in the deck palette, not official logos. Official logos would need SVGs downloaded from each project's site. I haven't downloaded anything; I can swap them in if you approve.

## Checks

- Validation: `validate.py --original Template.pptx` reports "All validations PASSED!"
- Part diff: the draft differs from `Crucible.pptx` only in `ppt/slides/slide8.xml`.
- Evidence: `PRESERVED_EVIDENCE.sha256` reports all 1497 files OK.
- Render: Keynote PDF export, then `pdftoppm -f 8 -l 8 -r 192` (1920 × 1080), saved to `previews/slide-technology-stack.png`; inspected for clipping, wrapping and overlap.
- Text sizes: technology names 15 pt, lines 9 pt, chips 7.5 pt, strip items 10 / 8.5 pt, footer 7.5 pt.
- Not merged into `Crucible.pptx`; that waits for your approval.

## Revision 2 (decluttered)

Slide 8 is rebuilt by the same `tools/build_slide_tech.py`; revision 1's builder is kept at `backups/build_slide_tech.v1.py`. Changes:

- **Cards:** one round icon per card instead of two monogram tiles; no chips. Versions are one muted line at the bottom of the card. Names are 17 pt, lines 10 pt.
- **Removed:** the Evidence box and the long versions footer.
- **AI orchestration strip:** items are 11 pt. "Live model calls · not yet run" became "○ Live models · plug-in ready, not yet used"; it is still accurate, because no live call has ever been made.
- **Legend:** one line explains the dots: "● in use ○ ready, not yet used".
- **Repository intelligence line:** now "Exact-commit snapshots, line-level facts."
