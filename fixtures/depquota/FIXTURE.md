# SYNTHETIC FIXTURE: not the organiser repository

`depquota` is a small hand-written, first-party Python project (Phase C). It exists only to
exercise Crucible's Harbor integration on a *dependency-bearing* environment:

- `pyproject.toml` with a src layout (`src/depquota`, import root `src`);
- one pinned runtime dependency, `humanize==4.9.0`, installed at image build time;
- a pytest suite, one test of which calls the installed dependency directly.

No result measured on this fixture may be reported as a result on the organiser repository.
Written in a Claude Code session (team.toml identity `agent:claude-opus-5-5-session`).
