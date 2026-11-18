"""Repository + contract -> Harbor 0.26.0 task, with a provenance manifest and a mandatory lint.

Provenance that has no place in Harbor's task schema goes into `[metadata]` (which Harbor
accepts as free-form; verified with `harbor lint --select ALL`, no unknown-config-field) and,
in full, into `evidence/harbor_manifest.json` next to the task. No unsupported field is ever
written into task.toml outside [metadata]."""
from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path

from crucible import contract as C
from crucible import repo as R
from crucible.harborx import PINNED_HARBOR, cli
from crucible.harborx import lint as LINT
from crucible.package import build_task


class TaskRejected(RuntimeError):
    def __init__(self, msg, lint_result=None):
        super().__init__(msg)
        self.lint_result = lint_result


def _sha_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def build_harbor_task(out: Path, *, name: str, repo: Path, reference_overlay: Path, contract: dict,
                      regression_ids: list[str], run_id: str, lint_dir: Path, requirements: str = "",
                      import_roots: tuple[str, ...] = (".",), extra_solutions: dict | None = None,
                      layer_timeout: int = 60, label: str = "FIXTURE") -> tuple[Path, dict]:
    """Package, write the manifest, lint. Raises TaskRejected if lint is not clean."""
    task = build_task(out, name=name, repo=repo, reference_overlay=reference_overlay, contract=contract,
                      regression_ids=regression_ids, requirements=requirements, import_roots=import_roots,
                      extra_solutions=extra_solutions, layer_timeout=layer_timeout)
    cfg = tomllib.loads((task / "task.toml").read_text())
    prov = json.loads((task / "evidence" / "provenance.json").read_text())
    harbor_v = cli.harbor_version()
    man = {
        "schema": "crucible-harbor-manifest/1",
        "label": label,
        "task_id": contract["task_id"],
        "harbor_task_name": cfg["task"]["name"],
        "certification_run_id": run_id,
        "starting_repository": {"commit": cfg["metadata"]["repo_commit"], "dirty": cfg["metadata"]["repo_dirty"],
                                "tree_sha256": cfg["metadata"]["repo_tree_sha256"],
                                "subpath": cfg["metadata"]["repo_subpath"]},
        "contract_sha256": C.sha256_of(contract),
        "environment": {"base_image": cfg["metadata"]["base_image"],
                        "agent_dockerfile_sha256": _sha_file(task / "environment" / "Dockerfile"),
                        "verifier_dockerfile_sha256": _sha_file(task / "tests" / "Dockerfile"),
                        "requirements_sha256": hashlib.sha256(requirements.encode()).hexdigest(),
                        "requirements": requirements.splitlines(),
                        "import_roots": list(import_roots),
                        "environment_tree_sha256": prov["package"]["environment_tree_sha256"],
                        "verifier_tree_sha256": prov["package"]["verifier_tree_sha256"]},
        "harbor_version": harbor_v,
        "harbor_pinned": PINNED_HARBOR,
        "crucible_version": cfg["metadata"]["crucible_version"],
        "crucible_commit": cfg["metadata"]["crucible_commit"],
        "task_toml_sha256": _sha_file(task / "task.toml"),
    }
    lr = LINT.lint(task, lint_dir, name=f"lint-{Path(out).name}")
    man["lint"] = {"status": lr.status, "returncode": lr.returncode, "findings": lr.findings,
                   "json_path": lr.json_path, "selection": "ALL"}
    R.write_json(task / "evidence" / "harbor_manifest.json", man)
    if not lr.ok:
        raise TaskRejected(f"harbor lint rejected {task}: {lr.status} {[f.get('rule') for f in lr.findings]}", lr)
    return task, man
