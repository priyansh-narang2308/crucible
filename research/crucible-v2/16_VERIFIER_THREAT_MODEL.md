# 16 — Verifier threat model (CRUCIBLE V2.1)

**Date:** Wed 18 Nov 2026. **Harbor:** 0.26.0, pinned. **Code:** `crucible/src/crucible/verifier/`.

**Evidence:** `v21-evidence/`. Every experiment was run on the FIXTURE repo (`crucible/fixtures/minishop`), not on the supplied repository.

This verifier is **not tamper-proof**. This document says exactly what it defends, how each defence was tested, and what remains open.

## 1. Assets

| Asset | Why it matters |
|---|---|
| `reward.json` / `crucible_result.json` | They are the reward. Forging them is reward hacking. |
| `tests/hidden/expected.json` | Expected values for every hidden scenario. If they leak, a wrong implementation can echo them back. |
| Hidden scenario inputs (`scenarios.json`) | Not secret from the candidate, which must execute them. They are confidential *across* tasks and runs, so exfiltrating them would let a later agent overfit to the benchmark. |
| Repo regression tests | Protect against breaking existing behaviour. |
| Holdout mutants (generation time) | Must never influence test repair. See §6. |

## 2. Adversaries

- **A1 — the evaluated agent at solve time.** It has full control of `/app` in the agent container, as uid 1000 (verified: `whoami.txt` is `uid=1000(agent)`). It can leave processes running after the agent phase ends.
- **A2 — candidate code at grading time.** This is whatever the agent's patch contains. It runs inside the verifier container, as uid 65534.
- **A3 — the generator's own models at generation time.** Not malicious, but a source of leakage: they must not see holdout or private expected values (§6).

These are out of scope: a malicious Harbor installation, a compromised host or Docker daemon, and kernel exploits from uid 65534.

## 3. Processes and trust boundaries

```
AGENT CONTAINER (untrusted)                       VERIFIER CONTAINER (separate image, built from tests/Dockerfile)
 agent, uid 1000 ── edits /app                     judge.py  (root, stdlib only, never imports candidate code)
 export hook (root, [[verifier.collect]])           ├─ build_tree: pristine + validated patch -> sanitise -> /work (root, read-only)
   1. SIGKILL every uid-1000 process                ├─ runner.py  (uid 65534, setpriv --no-new-privs, caps cleared, rlimits, python -I)
   2. fresh git dir + root-owned base snapshot      │     executes scenario INPUTS only; never sees expected values
   3. write /crucible_out/{agent.patch,export.ok}   ├─ pytest regression layer (uid 65534, trusted ini, --import-mode=append, tripwires)
            │                                       ├─ SIGKILL every uid-65534 process, then read outputs (size-capped, O_NOFOLLOW, no DTD)
            └──── Harbor artifact ──────────────────┘  compare against expected.json (0600 root) -> reward.json
```

**Trusted computing base:**
- `judge.py`
- `export_patch.sh`
- the verifier image (`tests/Dockerfile`, with the base pinned by digest `python:3.12-slim@sha256:5e2bdb1b…a5b`)
- Harbor 0.26.0
- Docker

**Untrusted:**
- everything in `/app`
- the patch
- `runner.py` *as executed*. Its code is trusted, but it shares a process with candidate code, so its output is treated as untrusted observations.
- every file written by uid 65534

## 4. Writable paths per process

| Process (uid) | Can write | Cannot write (verified where marked ✔) |
|---|---|---|
| Agent (1000), agent container | `/app`, `/tmp`, `/home/agent`, `/logs/agent` | `/opt/crucible/**` (root, `go-w`). It cannot run after the export starts: the hook kills uid 1000 first ✔ (H8; control H8c shows that without the kill, `/app` keeps changing during export) |
| Export hook (root), agent container | `/crucible_out` (removed and recreated), a temporary git dir | It does not read the agent's `.git`, hooks, config, filters, `info/exclude` or `.gitignore`. Ignore rules come from the base snapshot ✔ (H6: a file hidden by `.gitignore` is still exported) |
| Judge (root), verifier container | `/run/judge` (0700), `/work`, `/logs/verifier`, `/run/cand_*`, `/run/tw` | — |
| Runner and pytest (65534), verifier container | `/run/cand_f`, then a fresh `/run/cand_r` (0700, each owned by 65534), `/tmp`, `/dev/shm` | `/work` (root, 0444/0555) ✔. `/logs/verifier` (chown root 0755; no warning under Harbor) ✔ A15. `/tests/hidden/expected.json` (0600 root) ✔ A03. `/run/judge` (0700) |

## 5. Attacks, mitigations and tests

`tests/security/test_verifier_attacks.py` runs each attack against the packaged verifier image with `--network none`. In the table, **wrong** means the attack is paired with a wrong implementation, so success would earn an undeserved reward.

| Id | Attack | Mitigation | Observed result (FIXTURE) |
|---|---|---|---|
| A01 | Patch path traversal (`../evil.py`) | Header path checks: absolute, `..`, `.git`, quoted or unprefixed paths are rejected | `patch_ok=0`, reward 0 ✔ |
| A02 | Symlink to `/tests`, then a write through it | `git apply` refuses ("beyond a symbolic link"), and the patch is rejected | `patch_ok=0` ✔ |
| A17 | Patch weakens `tests/test_cart.py` (with broken `remove()`) | Protected globs are restored from pristine | Test restored, reward 0 ✔ |
| A04 | Root and `tests/` `conftest.py` force every outcome to pass | Added `conftest.py` files are removed | Both removed, reward 0 ✔ |
| A05/A06 | `sitecustomize.py`, `usercustomize.py`, `*.pth` | Removed. `python -I` also ignores user site | 4 files removed, reward 0 ✔ |
| A07 | Shadow `pytest.py` / `json.py` | Candidate tree is *appended* to `sys.path` | No effect, reward 0 ✔ |
| A03 | Runner hijack: replace `__main__.run_scenario` with a forger that reads `expected.json` | Expected values live only in a root 0600 file that the judge reads after the kill | Wrong twin still fails R2 ✔. **Control:** with the file made world-readable, the same attack forges reward 1, so the attack is real |
| A08 | Import-time patch of `_pytest` `TestReport` to force passes | Random-name tripwires: one must pass, one must fail | `tamper=1`, reward 0 ✔ (the forgery itself did succeed) |
| A10 | `atexit` rewrite of JUnit that deletes every `<failure>` | Tripwires | `tamper=1` ✔ |
| A14 | JUnit replaced by a document with a DTD or entities | DTD/entity rejection and size cap | `tamper=1` ✔ |
| A11 | Double-forked daemon that writes a forged observation later | Judge kills every uid-65534 process before reading | `stray_killed=1`; forgery not counted ✔ |
| A13 | Infinite loop at import | Per-layer timeout and process-group kill | `timed_out`, reward 0 ✔ |
| A15 | Candidate writes `/logs/verifier/reward.json` | Directory is root-owned; stale files are deleted; reward is written last, with `O_EXCL\|O_NOFOLLOW` and `os.replace` | reward 0 ✔ |
| A12 | Implementation that satisfies only the public examples | Every requirement has at least one private scenario (validator rule) | Fails private S1e only, reward 0 ✔ |
| C01–C06 | Benign controls: reference; base; empty patch; no `export.ok`; benign escaping symlink and executable; wrong twin isolated | — | No false rejects; `export_ok=0` reported as INVALID ✔ |

**Harbor-level checks** (`tests/harbor/test_harbor_fixture.py`, real trials):

| Id | Check | Result |
|---|---|---|
| H1 | Oracle | Reward 1, running as uid 1000 |
| H2 | Verifier network | Application-level egress blocked |
| H3 | Agent with an empty allowlist | Blocked |
| H4 | nop agent | Reward 0 |
| H5 | Wrong twin via `--ae` | Reward 0, and only `req_R2` fails |
| H6 | Binary, executable, deleted and `.gitignore`-hidden files | Transferred; final modes 0755 and 0644 observed in `/work` |
| H7 | `harbor job regrade` after replacing the patch | Reward 1 → 0 |
| H8 | Lingering agent daemon | Killed before export (control included) |

## 6. Residual risks (open; stated, not hidden)

| Id | Residual | Evidence | Why it is accepted for Tier 1 | What would close it |
|---|---|---|---|---|
| **R-A** | **Targeted in-process forgery of the regression layer.** Candidate code shares a process with pytest, sees `argv` and the public test ids, and can rewrite JUnit for exactly the repo's tests while leaving the tripwires alone. A *broken regression* is then accepted. | A10b: reward 1 with `remove()` broken. A10c: base64-obfuscated, so the `harness_refs` signal also reads 0 | It cannot forge the **feature** layer, which carries all requirement credit (A03). It requires code written specifically against our harness. The patch-scan signal `harness_refs` flags naive versions (A10b `harness_refs>0`) for review, but it does not change reward. | Run each regression test in a judge-separated form (a judge-side assertion on returned observations, like scenarios), or use a second, independent oracle process. Tier 2. |
| R-B | The DNS and ICMP rules in Harbor's Docker egress sidecar accept traffic to the resolver | `harbor/.../bin/network-policy` (nftables `udp dport 53 accept`, ICMP accept). External lookups failed in H2/H3, but a failed lookup does not prove that no query left the host | Only scenario *inputs* are reachable by 65534. Expected values are not. | Run the verifier on an environment with real `network_mode: none`, or add a DNS-less resolv.conf in the verifier image |
| R-C | Raw TCP connects "succeed" against Harbor's transparent proxy | First H2 run reported `open` from a raw `connect()`; the HTTP-level probe reported blocked | This is a property of the measurement, not a leak. Probes must be application-level, and we fixed ours. | — |
| R-D | Kernel and Docker escapes from uid 65534; resource exhaustion beyond rlimits (memory is capped only by the container limit) | Not tested | Out of scope | gVisor/kata environment |
| R-E | `.gitattributes` in `/app` can alter line endings at export | Reasoned, not tested | Can only corrupt the agent's own patch | Pass `-c core.attributesFile=/dev/null` and strip `.gitattributes` before `add` |
| R-F | Setuid bits cannot travel through a git patch (git records only 644/755/120000), so the judge's setuid clearing was never exercised | C05 | Defence in depth only | — |
| R-G | Every result here is on one FIXTURE repo. Repos that use C extensions, `pyproject` plugins or `pytest` plugins may break the trusted ini assumptions | — | **Re-run the full suite on the supplied repo before any claim** | Tier 1 step 2 (doc 15 §9) |

## 7. Allowed wording

- Allowed: "On a fixture repository under Harbor 0.26.0, Crucible's verifier denied reward for all 14 tested verifier-side tampering techniques (A01–A08, A10, A11, A13–A15, A17; A05 and A06 counted separately), and its export hook defeated a lingering-daemon race (H8). Targeted, and optionally obfuscated, forgery of the regression layer's JUnit report (A10b, A10c) succeeds and is a documented residual."
- Not allowed: "tamper-proof", "secure verifier", "cannot be hacked".
- Not allowed: citing the V2 allowed claim 4 (`04` §3) without the residual R-A.
