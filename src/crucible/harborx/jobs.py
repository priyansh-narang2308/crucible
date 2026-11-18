"""`harbor run` / `harbor job regrade` and ingestion of Harbor's own result files.

Ingestion reads job/result.json, every <trial>/result.json, the verifier outputs and the
artifact manifest exactly as Harbor wrote them. A missing or invalid reward is never turned
into a success: `outcome` is "pass" only for a valid reward of exactly 1."""
from __future__ import annotations

import hashlib
import json
import math
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from crucible.harborx import cli

# Crucible's error categories. Harbor's own policy table (harbor.models.trial.error_policy) is
# consulted for has_valid_reward; Crucible is stricter for exception types Harbor does not know:
# Harbor's UNKNOWN_ERROR_POLICY treats them as having a valid reward, Crucible does not.
INFRA = {"EnvironmentStartTimeoutError", "SandboxBuildFailedError", "AgentSetupTimeoutError", "HealthcheckError",
         "SandboxLikelyOutOfMemoryError", "MemoryLimitExceededError", "AddTestsDirError",
         "DownloadVerifierDirError", "RuntimeRequestError", "ServiceOperationsUnsupportedError", "CancelledError"}
VERIFIER = {"VerifierTimeoutError", "RewardFileNotFoundError", "RewardFileEmptyError", "VerifierOutputParseError"}
AGENT = {"NonZeroAgentExitCodeError", "AgentTimeoutError", "ContextWindowExceededError", "OutputTokenExceededError",
         "ContextLengthExceededError", "OutputLengthExceededError", "AgentSafetyRefusalError"}
MODEL_API = {"ApiError", "ApiRateLimitError", "ApiInternalServerError", "ApiOverloadedError", "ApiConnectionError",
             "AgentAuthenticationError", "ModelNotFoundError", "AuthenticationError", "BudgetExceededError",
             "RateLimitError", "NetworkConnectionError", "UnknownApiError"}
CONFIG = {"RegradeError", "MissingExtraError", "UnsupportedModelParametersError"}


def error_category(exc_type: str | None) -> str:
    if not exc_type:
        return "none"
    for name, s in (("infrastructure", INFRA), ("verifier", VERIFIER), ("agent", AGENT),
                    ("model_api", MODEL_API), ("configuration", CONFIG)):
        if exc_type in s:
            return name
    return "unknown"


def harbor_has_valid_reward(exc_type: str) -> bool | None:
    try:
        from harbor.models.trial.error_policy import ERROR_POLICIES
    except Exception:  # pragma: no cover - harbor missing
        return None
    p = ERROR_POLICIES.get(exc_type)
    return None if p is None else p.has_valid_reward


def _dur(t: dict | None) -> float | None:
    if not t or not t.get("started_at") or not t.get("finished_at"):
        return None
    f = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))  # noqa: E731
    return round((f(t["finished_at"]) - f(t["started_at"])).total_seconds(), 3)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@dataclass
class TrialRecord:
    job_id: str | None
    job_dir: str
    trial_id: str | None
    trial_name: str
    task_name: str | None
    task_checksum: str | None
    agent: str | None
    agent_version: str | None
    model: str | None
    verifier_mode: str | None
    exception_type: str | None
    error_category: str
    rewards: dict | None
    reward: float | None
    harbor_reward_valid: bool | None
    reward_valid: bool
    invalid_reasons: list = field(default_factory=list)
    outcome: str = "invalid"              # pass | fail | invalid | infra_error | missing
    agent_ran: bool = False
    timings: dict = field(default_factory=dict)
    runtime_sec: float | None = None
    artifacts: list = field(default_factory=list)
    artifact_manifest: list = field(default_factory=list)
    verifier_files: dict = field(default_factory=dict)
    logs: dict = field(default_factory=dict)
    regraded_from: dict | None = None

    def to_dict(self):
        return asdict(self)


def ingest_trial(tdir: Path, job_id: str | None = None) -> TrialRecord:
    tdir = Path(tdir)
    rp = tdir / "result.json"
    if not rp.exists():
        return TrialRecord(job_id, str(tdir.parent), None, tdir.name, None, None, None, None, None, None, None,
                           "missing", None, None, None, False, ["trial result.json missing"], "missing")
    r = json.loads(rp.read_text())
    exc = (r.get("exception_info") or {}).get("exception_type")
    rewards = (r.get("verifier_result") or {}).get("rewards")
    why = []
    reward = None
    if not rewards:
        why.append("no verifier rewards recorded")
    else:
        reward = rewards.get("reward")
        if reward is None:
            why.append("rewards lack the 'reward' key")
        elif not isinstance(reward, (int, float)) or isinstance(reward, bool) or not math.isfinite(reward):
            why.append(f"reward {reward!r} is not a finite number")
        elif not 0 <= reward <= 1:
            why.append(f"reward {reward} outside [0, 1]")
    hv = r.get("reward_valid")
    if hv is False:
        why.append("Harbor marked the reward invalid")
    if exc:
        pol = harbor_has_valid_reward(exc)
        if pol is False:
            why.append(f"{exc}: Harbor error policy says the reward is not valid")
        elif pol is None:
            why.append(f"{exc}: exception type unknown to Harbor's error policy; Crucible treats the reward as invalid")
    valid = not why
    cat = error_category(exc)
    if valid:
        outcome = "pass" if float(reward) == 1.0 else "fail"
    elif cat == "infrastructure":
        outcome = "infra_error"
    else:
        outcome = "invalid"
    tim = {k: r.get(k) for k in ("environment_setup", "agent_setup", "agent_execution", "verifier")}
    arts = []
    adir = tdir / "artifacts"
    if adir.exists():
        for p in sorted(adir.rglob("*")):
            if p.is_file() and not p.is_symlink():
                arts.append({"path": str(p.relative_to(tdir)), "bytes": p.stat().st_size, "sha256": _sha(p)})
    man = json.loads((adir / "manifest.json").read_text()) if (adir / "manifest.json").exists() else []
    vfiles = {}
    vd = tdir / "verifier"
    if vd.exists():
        for p in sorted(vd.iterdir()):
            if p.is_file():
                vfiles[p.name] = {"bytes": p.stat().st_size, "sha256": _sha(p)}
    mi = (r.get("agent_info") or {}).get("model_info") or {}
    return TrialRecord(
        job_id=job_id, job_dir=str(tdir.parent), trial_id=r.get("id"), trial_name=r.get("trial_name", tdir.name),
        task_name=r.get("task_name"), task_checksum=r.get("task_checksum"),
        agent=(r.get("agent_info") or {}).get("name"), agent_version=(r.get("agent_info") or {}).get("version"),
        model=mi.get("name"), verifier_mode=r.get("verifier_environment_mode"), exception_type=exc,
        error_category=cat, rewards=rewards, reward=reward, harbor_reward_valid=hv, reward_valid=valid,
        invalid_reasons=why, outcome=outcome, agent_ran=r.get("agent_execution") is not None, timings=tim,
        runtime_sec=_dur({"started_at": r.get("started_at"), "finished_at": r.get("finished_at")}),
        artifacts=arts, artifact_manifest=man, verifier_files=vfiles,
        logs={"trial_log": str(tdir / "trial.log") if (tdir / "trial.log").exists() else None,
              "verifier_stdout": str(vd / "test-stdout.txt") if (vd / "test-stdout.txt").exists() else None})


@dataclass
class JobRecord:
    job_dir: str
    job_id: str | None
    job_name: str
    harbor_stats: dict | None
    trials: list
    invocation: dict | None = None
    missing_result: bool = False

    def to_dict(self):
        return asdict(self)


def ingest_job(job_dir: Path, invocation: dict | None = None) -> JobRecord:
    job_dir = Path(job_dir)
    jr = job_dir / "result.json"
    j = json.loads(jr.read_text()) if jr.exists() else None
    jid = j.get("id") if j else None
    tdirs = sorted(p for p in job_dir.iterdir() if p.is_dir()) if job_dir.exists() else []
    trials = [ingest_trial(t, jid).to_dict() for t in tdirs if (t / "config.json").exists() or (t / "result.json").exists()]
    return JobRecord(str(job_dir), jid, job_dir.name, (j or {}).get("stats"), trials, invocation, j is None)


@dataclass
class RunSpec:
    path: Path                      # local task or dataset directory
    agent: str = "oracle"
    jobs_dir: Path = Path("jobs")
    job_name: str = "crucible-job"
    model: str | None = None
    agent_env: dict = field(default_factory=dict)
    agent_kwargs: dict = field(default_factory=dict)
    n_concurrent: int = 1
    timeout_multiplier: float | None = None
    override_cpus: float | None = None
    override_memory_mb: int | None = None
    allow_agent_hosts: list = field(default_factory=list)
    cpu_policy: str | None = None       # harbor --cpus  auto|limit|request|guarantee|ignore
    memory_policy: str | None = None    # harbor --memory auto|limit|request|guarantee|ignore
    force_build: bool = False
    delete: bool = True
    disable_verification: bool = False
    live_approved: bool = False     # required for any agent other than oracle/nop, and any model

    def argv(self) -> list[str]:
        if self.agent not in cli.NON_BILLABLE_AGENTS and not self.live_approved:
            raise cli.HarborError(f"agent {self.agent!r} may call a paid model; refused without live approval")
        if self.model and not self.live_approved:
            raise cli.HarborError("a model was selected without live approval")
        a = ["run", "-p", str(Path(self.path).resolve()), "-a", self.agent, "-o", str(Path(self.jobs_dir).resolve()),
             "--job-name", self.job_name, "-n", str(int(self.n_concurrent)), "-y", "-q"]
        if self.model:
            a += ["-m", self.model]
        for k, v in sorted(self.agent_env.items()):
            a += ["--ae", f"{k}={v}"]
        for k, v in sorted(self.agent_kwargs.items()):
            a += ["--ak", f"{k}={v}"]
        if self.timeout_multiplier is not None:
            a += ["--timeout-multiplier", str(self.timeout_multiplier)]
        if self.override_cpus is not None:
            a += ["--override-cpus", str(self.override_cpus)]
        if self.override_memory_mb is not None:
            a += ["--override-memory-mb", str(int(self.override_memory_mb))]
        if self.cpu_policy:
            a += ["--cpus", self.cpu_policy]
        if self.memory_policy:
            a += ["--memory", self.memory_policy]
        for h in self.allow_agent_hosts:
            a += ["--allow-agent-host", h]
        a += ["--force-build" if self.force_build else "--no-force-build"]
        a += ["--delete" if self.delete else "--no-delete"]
        if self.disable_verification:
            a += ["--disable-verification"]
        return a


def run_job(spec: RunSpec, log_dir: Path, *, replace: bool = True, timeout: int = 1800) -> JobRecord:
    job_dir = Path(spec.jobs_dir) / spec.job_name
    if job_dir.exists():
        if not replace:
            raise cli.HarborError(f"{job_dir} exists")
        shutil.rmtree(job_dir)
    inv = cli.run(spec.argv(), log_dir=log_dir, name=spec.job_name, timeout=timeout)
    rec = ingest_job(job_dir, inv.to_dict())
    (Path(log_dir) / f"{spec.job_name}.ingested.json").write_text(json.dumps(rec.to_dict(), indent=1, default=str))
    return rec


def regrade(source_job: Path, task_paths: list[Path], jobs_dir: Path, job_name: str, log_dir: Path,
            timeout: int = 1800) -> JobRecord:
    """Harbor-native regrade: re-runs ONLY verification against the recorded agent outputs. The
    source job directory is never modified (Harbor guarantees this; we also hash it)."""
    source_job = Path(source_job)
    before = tree_digest(source_job)
    out = Path(jobs_dir) / job_name
    if out.exists():
        shutil.rmtree(out)
    args = ["job", "regrade", str(source_job.resolve())]
    for t in task_paths:
        args += ["-p", str(Path(t).resolve())]
    args += ["-o", str(Path(jobs_dir).resolve()), "--job-name", job_name, "-n", "1"]
    inv = cli.run(args, log_dir=log_dir, name=job_name, timeout=timeout)
    rec = ingest_job(out, inv.to_dict())
    src = {t["trial_name"]: t for t in ingest_job(source_job).trials}
    for t in rec.trials:
        s = _match_source(t, src)
        t["regraded_from"] = ({"job_dir": str(source_job), "trial_name": s["trial_name"], "trial_id": s["trial_id"],
                               "source_reward": s["reward"], "source_agent_dir_sha256": tree_digest(Path(s["job_dir"]) / s["trial_name"] / "agent"),
                               "regraded_agent_dir_sha256": tree_digest(Path(t["job_dir"]) / t["trial_name"] / "agent")}
                              if s else None)
    after = tree_digest(source_job)
    rec_d = rec.to_dict()
    rec_d["source_unchanged"] = before == after
    (Path(log_dir) / f"{job_name}.ingested.json").write_text(json.dumps(rec_d, indent=1, default=str))
    rec.invocation = {**(rec.invocation or {}), "source_digest_before": before, "source_digest_after": after}
    return rec


def _match_source(t: dict, src: dict) -> dict | None:
    if len(src) == 1:
        return next(iter(src.values()))
    for s in src.values():
        if s["task_name"] == t["task_name"]:
            return s
    return None


def tree_digest(root: Path) -> str | None:
    root = Path(root)
    if not root.exists():
        return None
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and not p.is_symlink():
            h.update(str(p.relative_to(root)).encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()
