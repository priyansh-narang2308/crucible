# Slide 10: Deliverables (final with live links)

Built by `presentation/tools/build_slide10.py` (shared header and packaging in `tools/slide_common.py`).
Replaces `ppt/slides/slide10.xml` and injects live external hyperlink relationships into `ppt/slides/_rels/slide10.xml.rels`.
Every link is rendered in visual typography and is an active, clickable OpenXML / PDF hyperlink.

## Text on the slide

- **Eyebrow:** DELIVERABLES
- **Headline:** Everything needed to **run, inspect and verify** Crucible. ("run, inspect and verify" is in brand orange.)
- **Supporting line:** Each deliverable maps directly to an official Track 1 requirement, complete with verifiable artifacts and links.

| # | Deliverable | Description & Live Link | Metric & Unit |
|---|---|---|---|
| 01 | **Runnable source code** | The crucible CLI, engine, and multi-provider LLM runtime.<br>[github.com/priyansh-narang2308/crucible ↗](https://github.com/priyansh-narang2308/crucible) | **9** CLI commands |
| 02 | **Sample task packages** | Five click features as complete Harbor tasks with hidden tests.<br>[github.com/.../evidence/phase-a/build ↗](https://github.com/priyansh-narang2308/crucible/tree/main/evidence/phase-a/build) | **5** Harbor tasks |
| 03 | **Validation evidence** | Cryptographic certificates: ref 1.0, empty patch 0.0, 99.1% mutants killed.<br>[github.com/.../evidence ↗](https://github.com/priyansh-narang2308/crucible/tree/main/evidence) | **1,497** hashed evidence files |
| 04 | **Technical documentation** | Architecture breakdown, Harbor integration specs, and 16 phase reports.<br>[github.com/.../docs ↗](https://github.com/priyansh-narang2308/crucible/tree/main/docs) | **16** reports |
| 05 | **Walkthrough demo & UI** | FastAPI + HTMX Workbench UI, live runner, and CLI pipeline walkthrough.<br>[localhost:8000 · crucible serve ↗](https://github.com/priyansh-narang2308/crucible#crucible-workbench-ui) | **8** interactive UI views |

**Footer:** Target repository: pallets/click 8.5.1, commit cf19179e · verified on Harbor 0.25.0 & 0.26.0 · GitHub: [https://github.com/priyansh-narang2308/crucible ↗](https://github.com/priyansh-narang2308/crucible)

## Verification
- Embedded DrawingML relationships: 6 active external hyperlinks in `slide10.xml.rels`.
- Keynote PDF export: Verified via AppleScript with active clickable link annotations.
- Visual preview: Generated at `presentation/previews/slide-10.png`.
