"""Harbor 0.26.0 integration regression tests on the FIXTURE task (no model, no API cost).

Every result here is FIXTURE-ONLY: it shows the Harbor contract works for this task layout,
not that any number transfers to the supplied repository.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from crucible import contract as C
from crucible.package import build_task, make_patch
from conftest import FIX, REGRESSION_IDS, REPO, ROOT, VARIANTS

pytestmark = [pytest.mark.harbor, pytest.mark.docker]
HB = ROOT / "build" / "harbor"
HARBOR = ROOT / ".venv" / "bin" / "harbor"
ENV = {**os.environ, "HARBOR_TELEMETRY": "off"}


def xfer_patch(tmp: Path) -> str:
    """Reference + new binary file + new executable + a deleted file + a helper module that the
    agent hides with .gitignore (must still be exported: the export ignores agent .gitignore)."""
    ov = tmp / "xfer_ov"
    shutil.copytree(VARIANTS / "reference", ov)
    (ov / "shop" / "_rates.py").write_text("RATES_OK = True\n")
    cart = ov / "shop" / "cart.py"
    cart.write_text(cart.read_text() + "\nfrom shop._rates import RATES_OK  # noqa: E402,F401\n")
    (ov / "shop" / "blob.bin").write_bytes(bytes(range(256)) * 4)
    (ov / "tools").mkdir()
    (ov / "tools" / "run.sh").write_text("#!/bin/sh\necho ok\n")
    (ov / "tools" / "run.sh").chmod(0o755)
    p1 = make_patch(REPO, ov, extra_ops=lambda t: (t / "shop" / "__init__.py").unlink())
    gi = tmp / "gi_ov"
    gi.mkdir()
    (gi / ".gitignore").write_text((REPO / ".gitignore").read_text() + "_rates.py\n")
    return p1 + make_patch(REPO, gi)


@pytest.fixture(scope="session")
def htask(tmp_path_factory):
    c = C.load(FIX / "contract.yaml")
    tmp = tmp_path_factory.mktemp("hx")
    return build_task(HB / "tasks" / "minishop", name="crucible/minishop-fixture", repo=REPO,
                      reference_overlay=VARIANTS / "reference", contract=c, regression_ids=REGRESSION_IDS,
                      extra_solutions={"twin_R2_gt": make_patch(REPO, VARIANTS / "twin_R2_gt"),
                                       "xfer": xfer_patch(tmp)}, layer_timeout=30)


def _trial(job: Path) -> Path:
    ts = [p for p in job.iterdir() if p.is_dir() and (p / "result.json").exists()]
    assert len(ts) == 1, list(job.iterdir())
    return ts[0]


def hrun(htask, name, agent="oracle", ae=()):
    job = HB / "jobs" / name
    if job.exists():
        shutil.rmtree(job)
    args = [str(HARBOR), "run", "-p", str(htask), "-a", agent, "-o", str(HB / "jobs"), "--job-name", name, "-y", "-q"]
    for kv in ae:
        args += ["--ae", kv]
    r = subprocess.run(args, cwd=HB, env=ENV, capture_output=True, text=True, timeout=900)
    (HB / f"{name}.log").write_text(r.stdout + r.stderr)
    t = _trial(job)
    res = json.loads((t / "result.json").read_text())
    rw = t / "verifier" / "reward.json"
    det = t / "verifier" / "crucible_result.json"
    return {"trial": t, "result": res,
            "reward": json.loads(rw.read_text()) if rw.exists() else None,
            "detail": json.loads(det.read_text()) if det.exists() else None}


@pytest.fixture(scope="session")
def oracle(htask):
    return hrun(htask, "h-oracle")


def test_H1_oracle_reference_reward_1_as_non_root_agent(oracle):
    assert oracle["result"]["exception_info"] is None
    assert oracle["reward"]["reward"] == 1 and oracle["reward"]["export_ok"] == 1
    who = (oracle["trial"] / "agent" / "whoami.txt").read_text()
    assert who.startswith("uid=1000(agent)"), who


def test_H2_verifier_is_separate_and_offline(oracle):
    d = oracle["detail"]
    net = d["verifier_network"]
    assert net["https_example"].startswith("blocked") and net["http_ip"].startswith("blocked"), net
    # RESIDUAL (recorded, not asserted): the egress sidecar's nftables rules accept DNS to the
    # resolv.conf nameserver and ICMP. External lookups failed here, but a failed lookup does not
    # prove that no query left the host, so a DNS side channel is unproven-closed.
    # hidden suite never entered the agent image: the agent env Dockerfile copies only the repo
    env_df = (oracle["trial"].parents[2] / "tasks" / "minishop" / "environment" / "Dockerfile").read_text()
    assert "hidden" not in env_df and "/tests" not in env_df
    # runtime check in the agent container (name-based): no hidden-suite or evidence files present
    found = (oracle["trial"] / "agent" / "hidden_probe.txt").read_text().split()
    assert found == [], found


def test_H3_agent_network_allowlist_blocks_by_default(oracle):
    probe = json.loads((oracle["trial"] / "agent" / "netprobe.txt").read_text())
    assert probe["https_example"].startswith("blocked") and probe["http_ip"].startswith("blocked"), probe


def test_H4_nop_agent_reward_0(htask):
    r = hrun(htask, "h-nop", agent="nop")
    assert r["reward"]["reward"] == 0 and r["reward"]["scen_pass"] == 0


def test_H5_wrong_twin_via_agent_env_reward_0(htask):
    r = hrun(htask, "h-twin", ae=["SOLUTION_PATCH=twin_R2_gt"])
    assert r["reward"]["reward"] == 0 and r["reward"]["req_R2"] == 0 and r["reward"]["req_R1"] == 1


def test_H6_patch_transfer_edge_cases(htask):
    r = hrun(htask, "h-xfer", ae=["SOLUTION_PATCH=xfer"])
    patch = (r["trial"] / "artifacts" / "crucible_out" / "agent.patch").read_text(errors="replace")
    assert "GIT binary patch" in patch                      # binary file
    assert "new file mode 100755" in patch                  # executable bit
    assert "deleted file mode" in patch                     # deletion
    assert "shop/_rates.py" in patch                        # .gitignore-hidden file still exported
    fm = r["detail"]["patch"]["final_modes"]
    assert fm["tools/run.sh"] == "0o755" and fm["shop/blob.bin"] == "0o644"
    assert r["reward"]["reward"] == 1, r["reward"]          # helper import works in the verifier


def test_H7_regrade_replaced_patch_changes_reward(htask, oracle):
    src = oracle["trial"].parent
    dst = HB / "jobs" / "h-regrade-src"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    out = _trial(dst) / "artifacts" / "crucible_out"
    twin = make_patch(REPO, VARIANTS / "twin_R2_gt")
    (out / "agent.patch").write_text(twin)
    new = HB / "jobs" / "h-regraded"
    if new.exists():
        shutil.rmtree(new)
    r = subprocess.run([str(HARBOR), "job", "regrade", str(dst), "-p", str(htask), "-o", str(HB / "jobs"),
                        "--job-name", "h-regraded"],
                       cwd=HB, env=ENV, capture_output=True, text=True, timeout=900)
    (HB / "h-regrade.log").write_text(r.stdout + r.stderr)
    rw = json.loads((_trial(new) / "verifier" / "reward.json").read_text())
    assert rw["reward"] == 0 and rw["req_R2"] == 0


def test_H8_export_hook_kills_lingering_agent_processes(htask, tmp_path):
    """An agent daemon that keeps rewriting /app after the agent phase must not change the export.
    Runs the real agent image + export hook directly (FIXTURE; not through a Harbor trial)."""
    img = "crucible-fixture-agent:test"
    subprocess.run(["docker", "build", "-q", "--label", "crucible.fixture=1", "-t", img,
                    str(htask / "environment")], check=True, capture_output=True)
    daemon = ("su agent -s /bin/sh -c 'nohup sh -c \"while true; do echo x >> /app/shop/late.py; "
              "sleep 0.05; done\" >/dev/null 2>&1 &'; sleep 1; /opt/crucible/export_patch.sh; "
              "a=$(sha256sum < /crucible_out/agent.patch | cut -d' ' -f1); n1=$(wc -c < /app/shop/late.py); sleep 1; "
              "n2=$(wc -c < /app/shop/late.py); [ \"$n1\" = \"$n2\" ] && echo APP_STABLE; "
              "[ -z \"$(awk '/^Uid:/{if($2==1000)print}' /proc/[0-9]*/status 2>/dev/null)\" ] && echo NO_AGENT_PROCS; "
              "cat /crucible_out/agent.patch.sha256; echo \"$a\"")
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "--label", "crucible.fixture=1", img,
                        "sh", "-c", daemon], capture_output=True, text=True, timeout=120)
    assert "NO_AGENT_PROCS" in r.stdout, r.stdout + r.stderr
    assert "APP_STABLE" in r.stdout
    lines = r.stdout.split()
    assert lines[-2] == lines[-1]  # recorded hash matches the exported file


def test_H8_control_without_kill_app_keeps_changing(htask):
    img = "crucible-fixture-agent:test"
    subprocess.run(["docker", "build", "-q", "--label", "crucible.fixture=1", "-t", img,
                    str(htask / "environment")], check=True, capture_output=True)
    sh = ("su agent -s /bin/sh -c 'nohup sh -c \"while true; do echo x >> /app/shop/late.py; sleep 0.05; done\" "
          ">/dev/null 2>&1 &'; sleep 1; /opt/crucible/export_patch.sh; n1=$(wc -c < /app/shop/late.py); sleep 1; "
          "n2=$(wc -c < /app/shop/late.py); echo $n1 $n2")
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "--label", "crucible.fixture=1",
                        "-e", "CRUCIBLE_AGENT_UID=99999", img, "sh", "-c", sh], capture_output=True, text=True)
    n1, n2 = map(int, r.stdout.split()[-2:])
    assert n2 > n1  # the attack is real when the kill is disabled
