# Slide 9: Estimated implementation cost (draft)

Built by `presentation/tools/build_slide9.py` from `presentation/Crucible.pptx`. Only `ppt/slides/slide9.xml` changed; it is the template's "Estimated implementation cost (optional)" slide. `Template.pptx` and `Crucible.pptx` are unchanged. The template's header picture and gradient bar are kept, and every element is an editable shape or text box.

The template's placeholder line mentioned "organizer-provided Claude Code subscriptions, event model API credits". I removed it because neither has been confirmed.

Slide 8 (technology stack) has not been merged yet, so this draft still shows the template's slide 8. Slide 9 is independent of it.

## Text on the slide

- **Eyebrow:** ESTIMATED IMPLEMENTATION COST
- **Headline:** Cost-efficient by design. **Measurable** by execution. ("Measurable" is orange.)
- **Supporting line:** Crucible combines open-source engineering tools, controlled model usage and reusable execution environments to keep task generation and evaluation costs manageable.

### Four cost categories

| # | Category | Title | Description | Figure | Label | Note |
|---|---|---|---|---|---|---|
| 01 | Core software | Open-source stack | Python, Git, pytest, Harbor and uv: no paid licences or hosted services. | **$0** | ACTUAL | Licence fees across the whole engine. |
| 02 | AI model usage (orange border) | Budget-gated API | Hard spending cap, cost ledger, response caching and offline replay. | **$0.00** | RECORDED | 0 live calls so far. Future usage: **not yet measured** (orange). |
| 03 | Execution | Docker + Harbor | Containerised environments, Harbor oracle and nop checks, agent trials. | **13.7 min** | MEASURED | 15 Harbor trials on click, all run locally; no cloud bill. |
| 04 | Dev & operations | One workstation | Python 3.12, uv and Docker on a single machine; artefacts on local disk. | **0.3 GB** | MEASURED | Build output and evidence stored locally. |

### Cost controls (dark strip)

- **Budget limits:** checked before every call
- **Response caching:** every live answer recorded once
- **Offline replay:** re-runs make no API calls
- **Reusable Docker image:** one image for all five tasks
- **Capped Harbor trials:** one trial per run

**Footer:** Not counted: organiser credits or subscriptions (none confirmed) · team development time · hardware and electricity. Local agent trials used a free local model (Ollama), so no API spend.

## Actual versus estimated

| Item | Status | Basis |
|---|---|---|
| Incremental API spend so far | **Actual: $0.00** | Both cost ledgers (`evidence/phase-b/repair/replay_cost_ledger.jsonl`, `build/repair-record/ledger.jsonl`) have 2 entries each, all `"live": false`, `"model": "scripted"`, `"usd": 0.0`. Every click `factory_summary.json` has `"model_calls": 0`. |
| Organiser credits or subscriptions | **Not counted** | No official confirmation exists in the project. The slide does not assume any. |
| Future model usage | **Not yet measured** | `budget.toml` does not exist, so no live call can run. The team must write `max_usd` and per-model prices before the first call; `llm.py` refuses any call whose worst case would cross the cap. No price or projected total is shown, because there is no measured usage to base one on. |
| Local execution | **Measured time, unmetered cost** | 10 Harbor oracle/nop runs (150.2 s) plus 5 local agent trials (670.8 s) = 821 s ≈ 13.7 min. These figures come from `factory_summary.json` (`harbor_oracle`/`harbor_nop` `.seconds`) and `agents/results.json`. They ran on the team's own machine, so there was no cloud bill; power and hardware were not metered. |
| Storage | **Measured** | `crucible/build` 310 MB + `crucible/evidence` 11 MB ≈ 0.3 GB (`du -sh`). |
| Team development time, hardware, electricity | **Excluded** | Stated in the footer. |

The slide does not claim the whole project costs $0. Only licence fees and API spend are shown as $0, and both are backed by evidence.

## Where each item comes from

| Shown | Source |
|---|---|
| Open-source licences | Python (PSF), Git (GPL-2.0), pytest (MIT), Harbor 0.26.0 (`License-Expression: Apache-2.0` in its package metadata), uv (MIT/Apache-2.0). PyYAML (MIT) is the only runtime dependency. |
| Budget limits | `llm.py`: `Budget` (`max_usd`, `per_call_max_output_tokens`); `AnthropicProvider._raw` checks worst-case cost before each call. |
| Response caching | `Provider.complete` writes every live response into a `Cassette` keyed by sha256(role, model, prompt). |
| Offline replay | `ReplayProvider` serves only from the cassette; a miss is an error, never a live call. |
| Reusable Docker image | Census image `crucible-spec-click:894cb8220d1d` is the same for M1, M2, M3, M4 and M6. |
| Capped Harbor trials | `specfactory.py` runs `harbor run … -k 1`; every result records `"trials": 1`. |
| Local agent | `agents/results.json`: gemma4:e2b on Ollama, 5 trials, 145,393 input and 23,968 output tokens processed locally. No API was involved; reward 0.0 on every task. |

## Deliberately left out

- **No prices per token and no projected dollar total.** No live usage has been measured, and the brief allows only figures backed by pricing, usage or a documented budget. The `max_usd = 25.0` in the `llm.py` docstring is only an example, not a team budget, so it is not shown.
- **No savings percentages or charts.**
- **Docker version or licence terms.** Docker Desktop's free tier depends on the user's organisation, so the slide says "no cloud bill", not "free".

## Checks

- Validation: `validate.py --original Template.pptx` reports "All validations PASSED!"
- Part diff: the draft differs from `Crucible.pptx` only in `ppt/slides/slide9.xml`.
- Template SHA1 starts `983ed0b436fc` (unchanged). Evidence: `PRESERVED_EVIDENCE.sha256` reports all 1497 files OK.
- Render: Keynote PDF export, then `pdftoppm -f 9 -l 9 -r 192` (1920 × 1080), saved to `previews/slide-09.png`; inspected for clipping, wrapping and overlap.
- Text sizes: headline 22 pt, card titles 13.5 pt, figures 19 pt, descriptions 9 pt, notes 8 pt, footer 7.5 pt.
- Not merged into `Crucible.pptx`; that waits for your approval.

## Revision 2 (decluttered)

Slide 9 is rebuilt by `tools/build_slide9.py`; revision 1's builder is kept at `backups/build_slide9.v1.py`. Every figure is unchanged. Changes:

- **Cards:** each has one icon, a category title, a one-line description, a 26 pt figure, one tag and one note line. The tags are now all **ACTUAL**, so it is obvious that these are recorded numbers. The only forward-looking item, future model usage, is the orange "not yet measured" note on card 02.
- **Text now on the cards:**
  - 01: "Python, Git, pytest, Harbor" · $0 · in licence fees
  - 02: "Budget-gated API calls" · $0.00 · Future use: not yet measured
  - 03: "Docker + Harbor trials" · 13.7 min · 15 trials, all run locally
  - 04: "One workstation, local disk" · 0.3 GB · build output + evidence
- **Cost controls:** one row of five labels without sub-lines: Budget cap · Response caching · Offline replay · Reusable Docker image · Capped Harbor trials.
- **Supporting line:** shortened to one line: "Open-source tools, controlled model usage and reusable environments keep costs manageable."
- **Footer:** shortened to "Not counted: organiser credits (none confirmed) · team time · hardware and electricity."
