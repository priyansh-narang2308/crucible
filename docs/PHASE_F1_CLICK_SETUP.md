# Phase F1: click intake, Harbor 0.25 and the spec-format spike

**Status: complete. Spend $0, no model calls.** Repository chosen: `pallets/click` (Track 1).
Evidence: `evidence/phase-f/click/` (redacted).

## 1. Repository and base commit

| Item | Value |
|---|---|
| Repository | `https://github.com/pallets/click.git` (cloned to `Developer/innodata/click`, unmodified) |
| Base | release tag **8.5.1**, released 2026-11-05 |
| `base_commit` | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` |
| Upstream after the base | 28 commits on `main` (to `08b803c`). Every feature candidate must be checked against these and `CHANGES.md` |
| Licence | BSD-3-Clause (`LICENSE.txt`) |
| Intake | `crucible intake`: every automatic check PASS; the only WARN is the manual Harbor row, settled below |

## 2. Harbor 0.25

* Installed `harbor==0.25.*` (resolved to **0.25.0**) into a **separate** venv, `crucible/.venv-harbor025/`
  (git-ignored). The 0.26.0 venv and all Phase B–E evidence are untouched.
* The task-config JSON schema printed by `harbor task schema` is **byte-identical** in 0.25.0 and
  0.26.0 (schema 1.4).
* The organisers' flags exist as specified: `-p`, `-a`, `-k/--n-attempts`, `-o/--jobs-dir`,
  `--no-delete`, `-y`.
* Paths confirmed from the 0.25 source: `/solution`, `/tests`, `/logs/verifier/reward.txt`.

## 3. The spec-format packager: `crucible.specpack`

It writes the layout the guide asks for: `instruction.md`, `task.toml` (`[metadata]` with `repo`,
`base_commit`, `license`), `environment/Dockerfile`, `solution/` and `tests/`. `tests/` holds
`fail_to_pass.json` and `pass_to_pass.json`, the feature tests and the grader.

* **Environment.** The Dockerfile fetches exactly `base_commit` (depth 1, so there is no history and
  no remote to peek at), checks the hash, installs click's own pinned test dependencies from `uv.lock`,
  then installs click in editable mode.
* **Verifier.** `test.sh` restores `tests/` and `pyproject.toml` from a deterministic snapshot of the
  base commit and removes any pytest config the agent added. It then copies in the hidden feature
  tests and runs `grade.py` with **click's own pytest configuration**.
* **Reward.** It follows the guide's formula: 0.0 if any pass_to_pass test does not pass; otherwise
  passed fail_to_pass ÷ all fail_to_pass. If pytest cannot run, no reward is written, so Harbor
  reports null, as the guide specifies.
* **pass_to_pass** comes from a census: click's full suite run 3 times **inside the task image
  itself**, with no network. Only tests that pass in all 3 runs are included.

## 4. Spike results (Harbor 0.25.0, the organisers' exact commands)

The feature was a deliberate plumbing toy (`click._spike.double/triple`). It is **not** a submission
task.

| Check | Command | Expected | Got |
|---|---|---|---|
| nop | `harbor run -p <task> -a nop -k 1 -o <out> --no-delete -y` | 0.0 | **0.0** |
| oracle | `harbor run -p <task> -a oracle -k 1 -o <out> --no-delete -y` | 1.0 | **1.0** |
| partial credit | oracle on a variant implementing 1 of 2 functions | 0.5 | **0.5** |
| regression | oracle on a variant that also breaks `click.unstyle` | 0.0 | **0.0** (327 pass_to_pass broken) |

* Census: **2434 stable pass, 0 flaky, 0 failing, 25 skipped** (platform-specific skips). Each run
  took about 3 s.
* Harbor wall time: about 12–18 s per job.

## 5. Problems found and fixed

1. **Our generic baseline drops the repository's pytest configuration.** `crucible profile --baseline`
   runs with Crucible's own ini, so click's `addopts = -m 'not stress'` was lost and the stress tests
   ran for many minutes. The run was stopped. Spec tasks now use the census, which runs inside the
   task image with the repository's own config.
2. **24 tests failed at base on the first census:** every `echo_via_pager[...less...]` case. The
   cause was environmental: `python:3.12-slim` has no `less` binary. Adding `less` to the image fixed
   it (0 failures). Without the fix, the task would have started from a commit where existing tests
   fail, which the guide forbids.

## 6. Known limits (honest)

* **Weaker than our hardened judge.** In the spec's shared-verifier mode, the agent runs as root in the
  same container, so it could in principle tamper with pytest itself in site-packages. Restoring the
  test tree and config defeats the common tampering routes, but not this one. Crucible's hardened
  judge (separate uid, hidden expectations, shadow canaries) remains available as an optional extra
  layer and is not part of the standard reward.
* **Building the environment needs network** (`git fetch` from GitHub, `pip install`). The tests
  themselves need none: the census ran with `--network none`.

## 7. Reproduce

```bash
cd Developer/innodata
git clone https://github.com/pallets/click.git click && git -C click checkout 8.5.1
cd crucible
python3 -m venv .venv-harbor025 && .venv-harbor025/bin/pip install "harbor==0.25.*"
.venv/bin/crucible intake ../click --out build/phase-f/click/intake
.venv/bin/python -u scripts/spike_harbor025.py --repo ../click --out build/phase-f/spike
.venv/bin/python -m pytest -q tests/phase_f
```

## 8. Next (Phase F2, needs approval)

Feature discovery on click: analysis, detectors and labelled manual candidates. Each candidate is
checked against the 28 later upstream commits and `CHANGES.md`. The top candidates go to the human,
who approves **5 distinct** features before any task is generated.
