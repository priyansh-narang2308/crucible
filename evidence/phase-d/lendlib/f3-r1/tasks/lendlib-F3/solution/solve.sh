#!/bin/sh
set -eu
P="/solution/${SOLUTION_PATCH:-reference}.patch"
# diagnostics only (never graded): who the agent runs as, and what its network policy allows
mkdir -p /logs/agent 2>/dev/null || true
id > /logs/agent/whoami.txt 2>/dev/null || true
find / -xdev \( -name expected.json -o -name scenarios.json -o -name contract.yaml -o -name judge.py -o -path /tests -o -path /evidence \) 2>/dev/null > /logs/agent/hidden_probe.txt || true
python3 - > /logs/agent/netprobe.txt 2>&1 <<'PY' || true
import json, socket, urllib.request
out = {}
for name, url in (("https_example", "https://example.com/"), ("http_ip", "http://1.1.1.1/")):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            out[name] = "open (HTTP %d)" % r.status
    except Exception as e:
        out[name] = "blocked (%s)" % type(e).__name__
try:
    socket.getaddrinfo("example.com", 443); out["dns"] = "resolves"
except OSError as e:
    out["dns"] = "blocked (%s)" % type(e).__name__
print(json.dumps(out))
PY
cd /app
if [ -s "$P" ]; then git apply --binary --whitespace=nowarn "$P"; fi
