"""Known, documented residual risks (research/crucible-v2/16_VERIFIER_THREAT_MODEL.md §residuals).
Every certificate carries this list so a reader never sees a status without its caveats."""

RESIDUALS = [
    {"id": "R-A", "severity": "high", "layer": "regression", "status": "open (narrowed in Phase B5 and Phase E prep)",
     "summary": "Regression tests run inside processes that execute candidate code. Each test runs in its own "
                "isolated process with exit-status authority, cross-checked against its JUnit record, a "
                "tripwired combined run, and a hidden randomly named shadow copy of the test that must agree "
                "in every channel. Detected: JUnit-only rewrites, fabricated/missing/truncated/malformed records, "
                "import-time exits, blanket runner patches, and forgery targeted by test name or node id "
                "(test_R12, test_R13). Still succeeds: forgery targeted by the test's code or source content, "
                "which follows the shadow copy (test_R14). The verifier reports trust_level "
                "'isolated_targetable'; certification.toml requires 'independent_oracle', so CERTIFIED is "
                "impossible while this residual is open. The feature layer, which carries all requirement "
                "credit, is not affected.",
     "mitigation_planned": "observe regression outcomes outside every candidate process (independent oracle)"},
    {"id": "R-B", "severity": "medium", "layer": "network",
     "summary": "Harbor's no-network verifier sidecar still accepts DNS (udp/53) and ICMP to the resolver.",
     "mitigation_planned": "verifier on a real network_mode none, or a DNS-less resolv.conf"},
    {"id": "R-D", "severity": "medium", "layer": "sandbox",
     "summary": "Kernel/Docker escapes from uid 65534 and memory exhaustion beyond the container limit are untested.",
     "mitigation_planned": "gVisor/kata runtime"},
    {"id": "R-E", "severity": "low", "layer": "export",
     "summary": ".gitattributes in /app can alter line endings of the agent's own exported patch.",
     "mitigation_planned": "core.attributesFile=/dev/null at export"},
    {"id": "R-F", "severity": "low", "layer": "patch",
     "summary": "Setuid bits cannot travel through a git patch; the judge's setuid clearing is defence in depth only.",
     "mitigation_planned": None},
    {"id": "R-G", "severity": "high", "layer": "generality",
     "summary": "Verifier hardening was tested on one fixture repository; repos with C extensions or pytest "
                "plugins may break the trusted-ini assumptions until re-run on that repository.",
     "mitigation_planned": "re-run the security suite on every supplied repository"},
]


def for_certificate(extra: list[dict] | None = None) -> list[dict]:
    return [dict(r) for r in RESIDUALS] + list(extra or [])
