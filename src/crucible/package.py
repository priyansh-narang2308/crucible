"""Write a Harbor 0.26.0 task package (separate verifier, collect-hook patch transfer,
trusted judge) from: base repo, reference overlay, contract, regression test ids."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from importlib import resources
from pathlib import Path

from crucible import contract as C

PY_IMAGE = "python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b"  # index digest, resolved 2026-11-18
TEST_DEPS = "pytest==8.3.3"


def make_patch(base: Path, overlay: Path | None = None, extra_ops=None) -> str:
    """git binary diff from `base` to `base + overlay` (overlay files replace/add)."""
    with tempfile.TemporaryDirectory() as td:
        t = Path(td) / "t"
        shutil.copytree(base, t, symlinks=True)
        g = ["git", "-c", "user.email=c@c", "-c", "user.name=c", "-c", "core.hooksPath=/dev/null"]
        subprocess.run(g + ["init", "-q"], cwd=t, check=True)
        subprocess.run(g + ["add", "-A"], cwd=t, check=True)
        subprocess.run(g + ["commit", "-qm", "base"], cwd=t, check=True)
        if overlay is not None:
            shutil.copytree(overlay, t, symlinks=True, dirs_exist_ok=True)
        if extra_ops:
            extra_ops(t)
        subprocess.run(g + ["add", "-A"], cwd=t, check=True)
        return subprocess.run(g + ["diff", "--cached", "--binary", "HEAD"], cwd=t, check=True,
                              capture_output=True, text=True).stdout


def _verifier_file(name: str) -> str:
    return (resources.files("crucible.verifier") / name).read_text()


def build_task(out: Path, *, name: str, repo: Path, reference_overlay: Path, contract: dict,
               regression_ids: list[str], base_image: str = PY_IMAGE, extra_solutions: dict | None = None,
               agent_user: str | None = "agent", agent_allowed_hosts: list[str] | None = None,
               layer_timeout: int = 120) -> Path:
    if out.exists():
        shutil.rmtree(out)
    (out / "environment").mkdir(parents=True)
    (out / "solution").mkdir()
    (out / "tests" / "crucible").mkdir(parents=True)
    (out / "tests" / "hidden").mkdir()
    (out / "evidence").mkdir()

    rep = C.validate(contract)
    if not rep.ok:
        raise ValueError(f"contract invalid: {rep.errors}")
    instruction = C.render_instruction(contract)
    assert not C.instruction_contains_examples(contract, instruction)
    (out / "instruction.md").write_text(instruction)

    # --- agent environment
    shutil.copytree(repo, out / "environment" / "repo", symlinks=True)
    (out / "environment" / "export_patch.sh").write_text(_verifier_file("export_patch.sh"))
    user_lines = ""
    if agent_user:
        user_lines = f"RUN useradd -m -u 1000 {agent_user} && chown -R {agent_user}:{agent_user} /app\n"
    (out / "environment" / "Dockerfile").write_text(f"""FROM {base_image}
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir {TEST_DEPS}
COPY repo /opt/crucible/base
COPY repo /app
COPY export_patch.sh /opt/crucible/export_patch.sh
RUN chown -R root:root /opt/crucible && chmod -R a+rX,go-w /opt/crucible && chmod 0755 /opt/crucible/export_patch.sh \\
 && cd /app && git init -q && git add -A && git -c user.email=b@b -c user.name=b commit -qm base
{user_lines}WORKDIR /app
""")

    # --- solution (oracle). Extra solutions exist only for fixture experiments.
    (out / "solution" / "reference.patch").write_text(make_patch(repo, reference_overlay))
    for k, txt in (extra_solutions or {}).items():
        (out / "solution" / f"{k}.patch").write_text(txt)
    (out / "solution" / "solve.sh").write_text("""#!/bin/sh
set -eu
P="/solution/${SOLUTION_PATCH:-reference}.patch"
# diagnostics only (never graded): who the agent runs as, and what its network policy allows
mkdir -p /logs/agent 2>/dev/null || true
id > /logs/agent/whoami.txt 2>/dev/null || true
find / -xdev \\( -name expected.json -o -name scenarios.json -o -name contract.yaml -o -name judge.py -o -path /tests -o -path /evidence \\) 2>/dev/null > /logs/agent/hidden_probe.txt || true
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
""")
    (out / "solution" / "solve.sh").chmod(0o755)

    # --- verifier (separate image; hidden suite; trusted judge)
    shutil.copytree(repo, out / "tests" / "pristine", symlinks=True)
    for f in ("judge.py", "runner.py", "launch_pytest.py", "pytest.ini"):
        (out / "tests" / "crucible" / f).write_text(_verifier_file(f))
    (out / "tests" / "test.sh").write_text(_verifier_file("test.sh"))
    (out / "tests" / "test.sh").chmod(0o755)
    scen, expected = C.hidden_suite(contract)
    (out / "tests" / "hidden" / "scenarios.json").write_text(json.dumps(scen, indent=1))
    (out / "tests" / "hidden" / "expected.json").write_text(json.dumps(expected, indent=1))
    (out / "tests" / "crucible" / "regression_ids.json").write_text(json.dumps(regression_ids, indent=1))
    (out / "tests" / "crucible" / "protected_paths.json").write_text(
        json.dumps(contract["regression"]["protected_paths"], indent=1))
    (out / "tests" / "Dockerfile").write_text(f"""FROM {base_image}
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir {TEST_DEPS}
COPY . /tests/
RUN chown -R root:root /tests && chmod -R a+rX,go-w /tests \\
 && chmod 0600 /tests/hidden/expected.json && chmod 0755 /tests/test.sh \\
 && rm -f /tests/Dockerfile
ENV CRUCIBLE_LAYER_TIMEOUT={layer_timeout}
""")

    # --- evidence (never copied into either image)
    import yaml
    (out / "evidence" / "contract.yaml").write_text(yaml.safe_dump(contract, sort_keys=False))

    hosts = json.dumps(agent_allowed_hosts or [])
    user_toml = f'user = "{agent_user}"\n' if agent_user else ""
    (out / "task.toml").write_text(f"""schema_version = "1.4"
artifacts = ["/crucible_out"]

[task]
name = "{name}"
description = "{contract['summary']}"
keywords = {json.dumps(sorted({'kind:' + q['kind'] for q in contract['requirements']}))}

[metadata]
crucible_version = "0.1.0"
contract_sha256 = "{C.sha256_of(contract)}"

[environment]
network_mode = "public"
cpus = 1
memory_mb = 1024

[agent]
timeout_sec = 600
network_mode = "allowlist"
allowed_hosts = {hosts}
{user_toml}
[verifier]
environment_mode = "separate"
timeout_sec = 300

[[verifier.collect]]
command = "/opt/crucible/export_patch.sh"
timeout_sec = 60
user = "root"

[verifier.environment]
network_mode = "no-network"
""")
    return out
