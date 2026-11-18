"""Known, documented residual risks (research/crucible-v2/16_VERIFIER_THREAT_MODEL.md §residuals).
Every certificate carries this list so a reader never sees a status without its caveats."""

RESIDUALS = [
    {"id": "R-A", "severity": "high", "layer": "regression",
     "summary": "Targeted in-process forgery of the regression layer's JUnit report succeeds (A10b, A10c). "
                "A broken regression can be accepted. The feature layer, which carries all requirement "
                "credit, is not affected. `harness_refs` flags naive attempts but does not change reward.",
     "mitigation_planned": "judge-separated regression observations or an independent oracle process (Tier 2)"},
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
