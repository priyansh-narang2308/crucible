# Phase B test summary

Generated 2026-11-18T14:23:41+00:00 at commit `2a937cee322c245283ec042370a959ca7513e23a` (dirty tree).

| Suite | Collected | Passed | Failed | Errors | Skipped | Residual demos | Exit | Seconds |
|---|---|---|---|---|---|---|---|---|
| Pure unit suite | 96 | 96 | 0 | 0 | 0 | 0 | 0 | 2.5 |
| Role-information-flow suite | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 0.6 |
| Holdout-integrity suite | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 17.9 |
| Reviewer-independence suite | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 0.5 |
| Repair-loop offline replay suite | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 11.2 |
| Security attack suite (Docker) | 38 | 38 | 0 | 0 | 0 | 2 | 0 | 74.4 |
| Docker verifier suite | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 54.7 |
| Fixture end-to-end CLI suite (Docker) | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 65.3 |

Residual demonstrations are tests ending in `_RESIDUAL`: they PASS when an attack still succeeds. They are evidence of open vulnerabilities, not security passes.

## Environment

```json
{
 "anthropic_api_calls": 0,
 "docker_cpus": "10",
 "docker_server": "29.9.3",
 "git_commit": "2a937cee322c245283ec042370a959ca7513e23a",
 "git_dirty": true,
 "harbor": "0.26.0",
 "note": "No live model calls are made by any suite.",
 "platform": "macOS-27.2.1-arm64-arm-64bit",
 "pytest": "8.3.3",
 "python": "3.12.12",
 "verifier_images": {
  "crucible-fixture-e2e:test": "sha256:51f52355ac3229c7c9f62f49ed1a8f0be1368a4eae24844eb74a34fc973de3d4",
  "crucible-fixture-repair:test": "sha256:d93c83d5c35e72e3ce199d5f159a00b9337742f0c2a0a0fc6a12a4eac9791ce0",
  "crucible-fixture-verifier:test": "sha256:ec8bb196d2b155bdaf2661a9311cc0dcee0b630bfe7365304752758b262e363c"
 }
}
```
