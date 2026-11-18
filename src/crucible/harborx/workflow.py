"""End-to-end Harbor workflow for one Crucible task (Phase C).

package + lint (mandatory) -> oracle -> nop -> repeat oracle/nop (reproducibility)
-> optional extra solutions (e.g. a wrong twin) -> optional regrade demonstration.
Writes `harbor_evidence.json`, which `crucible certify --harbor-evidence` turns into gates."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from crucible.harborx import cli, gates
from crucible.harborx import jobs as J


def run_checks(task: Path, work: Path, *, prefix: str, lint: dict | None, repeat: bool = True,
               extra_solutions: tuple[str, ...] = (), regrade_with: Path | None = None,
               override_cpus: float | None = None, override_memory_mb: int | None = None) -> dict:
    work = Path(work)
    jobs, logs = work / "jobs", work / "logs"
    cli.require_pinned()

    def run(agent, name, env=None):
        spec = J.RunSpec(path=task, agent=agent, jobs_dir=jobs, job_name=f"{prefix}-{name}",
                         agent_env=env or {}, override_cpus=override_cpus, override_memory_mb=override_memory_mb)
        return J.run_job(spec, logs).to_dict()

    ev: dict = {"task_dir": str(task), "lint": lint, "harbor_version": cli.harbor_version(),
                "commands": []}
    ev["oracle"] = run("oracle", "oracle")
    ev["nop"] = run("nop", "nop")
    if repeat:
        ev["oracle_repeat"] = run("oracle", "oracle-repeat")
        ev["nop_repeat"] = run("nop", "nop-repeat")
    ref = Path(task) / "solution" / "reference.patch"
    ev["expected_patch_path"] = str(ref)
    ev["expected_patch_sha256"] = hashlib.sha256(ref.read_bytes()).hexdigest()
    ev["extra"] = {s: run("oracle", f"sol-{s}", {"SOLUTION_PATCH": s}) for s in extra_solutions}
    if regrade_with is not None:
        ev["regrade_source"] = ev["oracle"]
        ev["regrade"] = J.regrade(Path(ev["oracle"]["job_dir"]), [regrade_with], jobs, f"{prefix}-regrade", logs).to_dict()
        ev["regrade"]["source_unchanged"] = json.loads((logs / f"{prefix}-regrade.ingested.json").read_text())["source_unchanged"]
    for k in ("oracle", "nop", "oracle_repeat", "nop_repeat", "regrade"):
        if ev.get(k) and ev[k].get("invocation"):
            ev["commands"].append(ev[k]["invocation"]["argv"])
    for s in ev["extra"].values():
        ev["commands"].append(s["invocation"]["argv"])
    ev["gates"] = [g.to_dict() for g in gates.all_gates(ev)]
    (work / "harbor_evidence.json").write_text(json.dumps(ev, indent=1, default=str))
    return ev


def modified_verifier_copy(task: Path, out: Path, edit) -> Path:
    """A copy of `task` whose verifier is changed by `edit(task_copy)` (regrade experiments)."""
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(task, out, symlinks=True)
    edit(out)
    return out
