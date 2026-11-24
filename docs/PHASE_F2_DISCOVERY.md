# Phase F2: feature discovery on pallets/click

**Status: waiting for human approval of 5 candidates.** Spend $0, no model calls. Nothing has
been generated.

```bash
.venv/bin/python scripts/run_phase_f.py discover --repo ../click \
    --manual factory/click/manual_candidates.json --census build/phase-f/spike/summary.json
```

Output: `build/phase-f/click/discovery/discovery.{json,md}`, copied to
`evidence/phase-f/click/discovery/`. `discovery_sha256` = `82d3e28a43b0…`; approvals bind to it.

## What ran

1. **AST intel** on click 8.5.1 (76 modules).
2. **Detectors D1–D5: 0 candidates.** They were designed for stateful business code (state
   machines, permission tables, loans). Click is a library with no such structures, so this result
   is expected and recorded as is. It is an honest gap: discovery for library-style repositories
   currently depends on labelled manual candidates.
3. **7 labelled manual candidates** (`factory/click/manual_candidates.json`). Each passes
   `check_manual`: every reference resolves to an analysed `path:line` (all 28 checked by hand to
   point at the intended code), every one of the 8 criteria is scored 1–5 with a reason, and the
   author is labelled `scripted:claude-code-session`.
4. **Automated upstream check** (new, `git grep`, no network). Each candidate's terms are searched in
   `src/` at the base commit and at upstream `main` (`08b803c`, 28 commits later). A hit on either
   rejects the candidate.
5. **Suite health** from the F1 census: 2434 stable pass, 0 flaky, 0 failing, so healthy.

Read-only searches of GitHub PRs and issues (via `gh`) added context that `git grep` cannot see:

* **No open PR** implements any candidate.
* **Aliases:** PR #1675 ("Integrate alias feature into core") was closed, so maintainers declined it
  for core.
* **Mutually exclusive options:** requested in issues #257, #509 and #2252, all closed without a core
  feature.

## Ranking

| Rank | Id | Candidate | Area | /40 |
|---|---|---|---|---|
| 1 | M1 | Response files (`@file` expands to arguments) | argument expansion | 37 |
| 2 | M4 | Conflicting options (`conflicts_with`) | option interactions | 37 |
| 3 | M2 | `click.Duration` type → `timedelta` | parameter types | 36 |
| 4 | M3 | `Choice(allow_prefix=True)` | Choice matching | 36 |
| 5 | M6 | Sensitive options (secrets never printed) | security / output | 34 |
| 6 | M5 | `min_count` / `max_count` for multiple options | option validation | 32 |
| 7 | M7 | Command aliases | dispatch / help | 30 (fit 2: declined upstream) |

## Problem found and fixed

The first run rejected M3, because the term `abbreviat` matched a comment about sentence
abbreviations ("vs.") in `utils.py`. The check behaved correctly, but the term was too broad. It was
replaced with precise identifiers (`allow_prefix`, `unique prefix`). Lesson: upstream terms must be
identifiers or distinctive phrases.

## Next (after approval)

For each approved candidate:

1. contract (requirements and scenarios), compiled to real pytest feature tests;
2. reference solution;
3. specpack task;
4. Harbor 0.25 nop/oracle;
5. mutation testing (wrong twins) for evidence.
