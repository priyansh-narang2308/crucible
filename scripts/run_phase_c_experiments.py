"""Phase C experiments through real Harbor 0.26.0 jobs (oracle/nop only, no model calls):

  invalid-reward   verifier writes no reward / malformed / out-of-range / missing 'reward' key
  timeouts         agent timeout (AgentTimeoutError) and verifier timeout (VerifierTimeoutError)
  network          agent: allowlist-empty (default), no-network, public, allowlist+host,
                   --allow-agent-host; verifier no-network probe; build-time install
  resources        memory cap exceeded, cpu/memory overrides, image reuse timing, disk growth
  dataset          two-task local dataset, metric.py probe, -n 2 concurrency, aggregator
  claude-code      `--print-config` and `--dry-run` ONLY (credentials scrubbed; nothing runs,
                   no model is called); establishes how a live trial would be configured

Variants are copies of the packaged depquota task with ONE documented edit each. Results go to
build/phase-c/<run_id>/experiments/*.json."""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from crucible.harborx import dataset as DS  # noqa: E402
from crucible.harborx import jobs as J  # noqa: E402
from crucible.harborx import lint as LINT  # noqa: E402

TEST_SH_HEAD = "#!/bin/sh\nset -u\nmkdir -p /logs/verifier\n"


def variant(base: Path, out: Path, *, toml=None, test_sh: str | None = None, solve_prefix: str | None = None) -> Path:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(base, out, symlinks=True)
    if toml:
        t = (out / "task.toml").read_text()
        for old, new in toml:
            assert old in t, old
            t = t.replace(old, new, 1)
        (out / "task.toml").write_text(t)
    if test_sh is not None:
        (out / "tests" / "test.sh").write_text(TEST_SH_HEAD + test_sh)
        (out / "tests" / "test.sh").chmod(0o755)
    if solve_prefix is not None:
        s = (out / "solution" / "solve.sh").read_text()
        s = s.replace("set -eu\n", "set -eu\n" + solve_prefix, 1)
        (out / "solution" / "solve.sh").write_text(s)
    return out


def one(work, task, name, agent="oracle", **kw) -> dict:
    rec = J.run_job(J.RunSpec(path=task, agent=agent, jobs_dir=work / "jobs", job_name=name, **kw), work / "logs")
    d = rec.to_dict()
    t = d["trials"][0] if d["trials"] else None
    return {"job": name, "job_id": d["job_id"], "returncode": d["invocation"]["returncode"],
            "seconds": d["invocation"]["seconds"], "trial": t}


def _summ(r):
    t = r["trial"] or {}
    return {k: t.get(k) for k in ("outcome", "reward", "reward_valid", "harbor_reward_valid", "exception_type",
                                  "error_category", "invalid_reasons", "agent_ran")} | {"job": r["job"], "seconds": r["seconds"]}


def exp_invalid_reward(work, base):
    cases = {
        "no-reward-file": "echo 'verifier ran but wrote nothing'\n",
        "malformed-json": "printf '{not json' > /logs/verifier/reward.json\n",
        "out-of-range": "echo '{\"reward\": 1.5}' > /logs/verifier/reward.json\n",
        "missing-reward-key": "echo '{\"score\": 1}' > /logs/verifier/reward.json\n",
        "empty-file": ": > /logs/verifier/reward.json\n",
    }
    out = {}
    for k, sh in cases.items():
        t = variant(base, work / "variants" / f"invalid-{k}", test_sh=sh)
        out[k] = {"test_sh": sh, **_summ(one(work, t, f"inv-{k}"))}
    return out


def exp_timeouts(work, base):
    a = variant(base, work / "variants" / "agent-timeout", toml=[("timeout_sec = 600", "timeout_sec = 15")],
                solve_prefix="sleep 120\n")
    v = variant(base, work / "variants" / "verifier-timeout",
                toml=[("[verifier]\nenvironment_mode = \"separate\"\ntimeout_sec = 300",
                       "[verifier]\nenvironment_mode = \"separate\"\ntimeout_sec = 15")],
                test_sh="sleep 120\necho '{\"reward\": 1}' > /logs/verifier/reward.json\n")
    return {"agent-timeout-15s": _summ(one(work, a, "to-agent")), "verifier-timeout-15s": _summ(one(work, v, "to-verifier"))}


ICMP_PROBE = """python3 - > /logs/agent/icmp.txt 2>&1 <<'PY' || true
import socket, struct
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
except OSError as e:
    print("icmp: socket refused for the agent uid (%s)" % type(e).__name__); raise SystemExit
s.settimeout(3)
try:
    s.sendto(struct.pack("!BBHHH", 8, 0, 0, 0, 1) + b"crucible", ("1.1.1.1", 0))
    d, a = s.recvfrom(1024)
    print("icmp: echo reply from %s" % a[0])
except OSError as e:
    print("icmp: no reply (%s)" % type(e).__name__)
PY
"""


def _probe(work, job):
    tdir = next(p for p in (work / "jobs" / job).iterdir() if p.is_dir() and (p / "result.json").exists())
    np_ = tdir / "agent" / "netprobe.txt"
    cr = tdir / "verifier" / "crucible_result.json"
    ic = tdir / "agent" / "icmp.txt"
    return {"agent_icmp": ic.read_text().strip() if ic.exists() else None,
            "agent_netprobe": json.loads(np_.read_text()) if np_.exists() and np_.read_text().strip().startswith("{") else
            (np_.read_text() if np_.exists() else None),
            "verifier_network": json.loads(cr.read_text()).get("verifier_network") if cr.exists() else None}


def exp_network(work, base):
    allow = '[agent]\ntimeout_sec = 600\nnetwork_mode = "allowlist"\nallowed_hosts = []'
    cases = {
        "agent-allowlist-empty(default)": (None, {}),
        "agent-no-network": ([(allow, '[agent]\ntimeout_sec = 600\nnetwork_mode = "no-network"')], {}),
        "agent-public": ([(allow, '[agent]\ntimeout_sec = 600\nnetwork_mode = "public"')], {}),
        "agent-allowlist-example.com": ([(allow, allow.replace("[]", '["example.com"]'))], {}),
        "agent-cli-allow-agent-host": (None, {"allow_agent_hosts": ["example.com"]}),
    }
    out = {}
    for k, (toml, kw) in cases.items():
        t = variant(base, work / "variants" / f"net-{re.sub(r'[^a-z0-9.-]', '', k)}", toml=toml, solve_prefix=ICMP_PROBE)
        r = one(work, t, f"net-{re.sub(r'[^a-z0-9.-]', '', k)}", **kw)
        out[k] = {**_summ(r), **_probe(work, r["job"]), "task_toml_agent": tomllib.loads((t / "task.toml").read_text())["agent"],
                  "cli_extra": kw}
    return out


def _docker_df():
    r = subprocess.run(["docker", "system", "df", "--format", "{{json .}}"], capture_output=True, text=True)
    return [json.loads(x) for x in r.stdout.splitlines() if x.strip()]


def _du(p: Path) -> int:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file() and not f.is_symlink())


def exp_resources(work, base):
    mem = variant(base, work / "variants" / "memory-hog", toml=[("memory_mb = 1024", "memory_mb = 256")],
                  solve_prefix="python3 -c \"b=b'\\x01'*(700*1024*1024); print(len(b))\" > /logs/agent/hog.txt 2>&1 || "
                               "echo \"hog exit $?\" > /logs/agent/hog.txt\n")
    out = {"docker_df_before": _docker_df()}
    out["memory-cap-256mb-alloc-700mb"] = _summ(one(work, mem, "res-memhog"))
    hog = next((work / "jobs" / "res-memhog").glob("*/agent/hog.txt"), None)
    out["memory-cap-256mb-alloc-700mb"]["agent_hog_txt"] = hog.read_text() if hog else None
    # `--cpus limit` with no [verifier.environment] cpus fails in the separate verifier env
    # (ValueError, recorded as an invalid reward): kept as evidence of that interaction.
    out["cpu-limit-policy-without-verifier-cpus"] = _summ(one(work, base, "res-cpulimit", cpu_policy="limit"))
    out["override-cpus-0.5-mem-512"] = _summ(one(work, base, "res-override", override_cpus=0.5, override_memory_mb=512))
    out["force-build"] = _summ(one(work, base, "res-forcebuild", force_build=True))
    out["cached-build"] = _summ(one(work, base, "res-cached"))
    # two independent `harbor run` processes at once on the same task (image reuse + isolation)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as ex:
        fo, fn = ex.submit(one, work, base, "res-concurrent-oracle"), ex.submit(one, work, base, "res-concurrent-nop", "nop")
        co, cn = fo.result(), fn.result()
    out["concurrent-2-jobs"] = {"oracle": _summ(co), "nop": _summ(cn)}
    out["docker_df_after"] = _docker_df()
    out["jobs_dir_bytes"] = _du(work / "jobs")
    return out


def exp_dataset(work, base, other):
    ds = DS.assemble([base, other], work / "dataset" / "crucible-fixtures")
    lints = {p.name: LINT.lint(p, work / "lint", name=f"lint-ds-{p.name}").status for p in ds.iterdir() if p.is_dir()}
    o = J.run_job(J.RunSpec(path=ds, agent="oracle", jobs_dir=work / "jobs", job_name="ds-oracle", n_concurrent=2),
                  work / "logs").to_dict()
    n = J.run_job(J.RunSpec(path=ds, agent="nop", jobs_dir=work / "jobs", job_name="ds-nop", n_concurrent=2),
                  work / "logs").to_dict()
    jr = json.loads((work / "jobs" / "ds-oracle" / "result.json").read_text())
    trials = o["trials"] + n["trials"]
    names = sorted({t["task_name"] for t in trials})
    agg = DS.aggregate(trials, expected=[(t, a) for t in names for a in ("oracle", "nop")])
    return {"dataset_dir": str(ds), "lint": lints,
            "metric_py_sentinel_exists": (ds / "METRIC_PY_WAS_LOADED").exists(),
            "harbor_metric_keys": {k: [list(m) for m in v.get("metrics", [])] for k, v in jr["stats"]["evals"].items()},
            "probe_metric_present": "crucible_probe_metric" in json.dumps(jr["stats"]),
            "oracle_seconds": o["invocation"]["seconds"], "nop_seconds": n["invocation"]["seconds"],
            "trials": [_summ({"job": t["job_dir"], "seconds": t["runtime_sec"], "trial": t}) | {"task": t["task_name"], "agent": t["agent"]}
                       for t in trials],
            "aggregate": agg}


def exp_claude_code(work, base):
    """Preflight only. Every argv carries --dry-run or --print-config; credentials are scrubbed
    from the environment, so even a mistaken live run could not authenticate."""
    from crucible.harborx import cli
    d = work / "claude-code-preflight"
    out = {}
    for name, extra in (("cc-config", ["--print-config"]), ("cc-dryrun", ["--dry-run", "-y"])):
        args = ["run", "-p", str(Path(base).resolve()), "-a", "claude-code", "-m", "anthropic/claude-sonnet-5-5", *extra,
                "-o", str((work / "jobs").resolve()), "--job-name", name]
        assert "--dry-run" in args or "--print-config" in args
        inv = cli.run(args, log_dir=d, name=name)
        so = Path(inv.stdout_path).read_text()
        out[name] = {"returncode": inv.returncode, "seconds": inv.seconds,
                     "job_dir_created": (work / "jobs" / name).exists(),
                     "nothing_run": "nothing was run" in so.lower() or name == "cc-config",
                     "scrubbed_env_key_count": len(inv.scrubbed_env_keys)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    work = ROOT / "build" / "phase-c" / a.run_id
    base = work / "tasks" / "depquota"
    if not base.exists():
        raise SystemExit(f"run scripts/run_phase_c_harbor.py --run-id {a.run_id} first")
    other = work / "tasks" / "minishop"
    if not other.exists():
        from crucible import contract as C
        from crucible.harborx import factory
        fx = ROOT / "fixtures" / "minishop"
        factory.build_harbor_task(other, name="crucible/minishop-fixture", repo=fx / "repo",
                                  reference_overlay=fx / "variants" / "reference", contract=C.load(fx / "contract.yaml"),
                                  regression_ids=["tests/test_cart.py::test_add_and_subtotal",
                                                  "tests/test_cart.py::test_add_same_sku_accumulates",
                                                  "tests/test_cart.py::test_remove",
                                                  "tests/test_cart.py::test_qty_must_be_positive"],
                                  run_id=a.run_id, lint_dir=work / "lint", label="FIXTURE")
    exps = {"invalid-reward": lambda: exp_invalid_reward(work, base), "timeouts": lambda: exp_timeouts(work, base),
            "network": lambda: exp_network(work, base), "resources": lambda: exp_resources(work, base),
            "dataset": lambda: exp_dataset(work, base, other),
            "claude-code": lambda: exp_claude_code(work, base)}
    (work / "experiments").mkdir(exist_ok=True)
    for k, f in exps.items():
        if a.only and k not in a.only:
            continue
        t0 = time.monotonic()
        r = f()
        r["_wall_seconds"] = round(time.monotonic() - t0, 1)
        (work / "experiments" / f"{k}.json").write_text(json.dumps(r, indent=1, default=str))
        print(k, "done", r["_wall_seconds"], "s", flush=True)


if __name__ == "__main__":
    main()
