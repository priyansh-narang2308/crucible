# Note on this run (written after it finished; the run's own files are unchanged)

* **Result:** 363/367 passed, 4 failed.
* **Every failure is in `11-harbor-integration/test_c11_network_policy.py`.** These tests
  assert that Harbor's `public` and allowlist network modes OPEN egress (DNS + HTTPS to
  example.com).
* **Cause: the host was offline during the run.** Checked immediately afterwards on the Mac
  itself:
  * `curl https://example.com`: "Resolving timed out";
  * a plain container: `gaierror: Temporary failure in name resolution`.
* **What this means:** the policies that BLOCK egress were still observed as blocking. Only the
  "opens" assertions could not be met.
* **Not caused by the commit.** The only verifier change in this commit (regression shadow
  copies) does not touch networking. The same 4 tests passed in run `dabb99fb7e9b` when the
  host was online.
* **To close:** re-run suite 11 when the host is online (see `docs/PHASE_E_READINESS.md` §8).

An earlier attempt at this commit ran while Docker Desktop was stopped (all Docker suites
skipped). It is NOT evidence and was moved to `build/phase-e/invalid-runs/`.
