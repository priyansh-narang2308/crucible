# Intake report: click

**Verdict: WARN**  
commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` dirty=False  
licence: BSD-3-Clause (LICENSE.txt)  
files: 179, LOC: {'Python': 29265}

| Area | Check | Status | Detail |
|---|---|---|---|
| provenance | git repository with a commit | PASS | cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 |
| provenance | clean working tree | PASS | clean |
| licence | licence file present | PASS | LICENSE.txt |
| licence | licence identified | PASS | BSD-3-Clause |
| language | primary language supported (Python) | PASS | primary=Python; census={'Python': 91} |
| dependencies | dependency manager | PASS | uv; lockfiles=['uv.lock'] |
| dependencies | reproducible pins | PASS | 0 runtime deps |
| dependencies | python version | PASS | >=3.10 |
| tests | test framework | PASS | pytest |
| tests | tests discovered | PASS | paths=['tests']; command=['python', '-m', 'pytest'] |
| structure | import roots | PASS | ["src"] |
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
