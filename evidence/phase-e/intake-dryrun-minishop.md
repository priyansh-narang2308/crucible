# Intake report: repo

**Verdict: BLOCK**  
commit `None` dirty=False  
licence: None (None)  
files: 5, LOC: {'Python': 57}

| Area | Check | Status | Detail |
|---|---|---|---|
| provenance | git repository with a commit | WARN | not a git checkout: provenance is a tree hash only |
| provenance | clean working tree | WARN | uncommitted changes or no git; snapshot with --allow-dirty and record it |
| licence | licence file present | BLOCK | no LICENSE/COPYING file: do not redistribute until the organisers confirm terms |
| language | primary language supported (Python) | PASS | primary=Python; census={'Python': 4} |
| dependencies | dependency manager | WARN | none; lockfiles=[] |
| dependencies | reproducible pins | PASS | 0 runtime deps; no lock file: pin before the baseline |
| dependencies | python version | PASS | unspecified (image default 3.12) |
| tests | test framework | PASS | pytest |
| tests | tests discovered | PASS | paths=['tests']; command=['python', '-m', 'pytest'] |
| structure | import roots | PASS | ["."] |
| environment | no network in source | PASS | none found (verifier and baseline run offline) |
| environment | no external services | PASS | none found (no Postgres/MySQL/Redis/Mongo clients) |
| environment | container files | PASS | none |
| environment | large files (>5 MB) | PASS | none |
| security | no committed secrets | PASS | none matched (heuristic regex) |
| harbor | organiser task-interface spec | WARN | manual: compare its task.toml/schema, reward format and submission layout with harborx (Harbor 0.26.0, schema 1.4) |

## Next steps (these execute repository code; run only after review)

1. `crucible profile <repo> --baseline --runs 3   # Docker, offline: stable/flaky/failing tests`
1. `scripts/run_phase_d.py discover --repo <repo>  # intel + 3–5 scored candidates`
1. `human approval of one candidate (recorded, hash-chained)`
1. `contract -> reference -> twins -> scripts/run_phase_d.py factory`
