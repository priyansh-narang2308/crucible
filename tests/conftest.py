import json
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

from crucible import contract as C
from crucible.package import build_task, make_patch

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "fixtures" / "minishop"           # FIXTURE, not the supplied repo
REPO = FIX / "repo"
VARIANTS = FIX / "variants"
REGRESSION_IDS = [
    "tests/test_cart.py::test_add_and_subtotal",
    "tests/test_cart.py::test_add_same_sku_accumulates",
    "tests/test_cart.py::test_remove",
    "tests/test_cart.py::test_qty_must_be_positive",
]
IMAGE = "crucible-fixture-verifier:test"


@pytest.fixture(scope="session")
def contract():
    return C.load(FIX / "contract.yaml")


@pytest.fixture(scope="session")
def task_dir(contract, tmp_path_factory):
    out = ROOT / "build" / "fixture-minishop-task"
    extra = {name: make_patch(REPO, VARIANTS / name) for name in
             ("twin_R2_gt", "twin_R1_ignore_unknown", "twin_R3_stack")}
    return build_task(out, name="crucible-fixture/minishop-discount-codes", repo=REPO,
                      reference_overlay=VARIANTS / "reference", contract=contract,
                      regression_ids=REGRESSION_IDS, extra_solutions=extra, layer_timeout=20)


def docker_ok():
    return shutil.which("docker") and subprocess.run(["docker", "info"], capture_output=True).returncode == 0


@pytest.fixture(scope="session")
def verifier_image(task_dir):
    if not docker_ok():
        pytest.skip("docker not available")
    subprocess.run(["docker", "build", "-q", "--label", "crucible.fixture=1", "--label", "crucible.kind=fixture", "-t", IMAGE,
                    str(task_dir / "tests")], check=True, capture_output=True)
    return IMAGE


@pytest.fixture
def run_judge(verifier_image, tmp_path, request):
    """Run the packaged verifier on a patch exactly as Harbor would (no network)."""
    def _run(patch: str | None, *, export_ok=True, pre: str = "", timeout_env: int | None = None):
        d = tmp_path / uuid.uuid4().hex[:8]
        pdir, odir = d / "crucible_out", d / "verifier"
        pdir.mkdir(parents=True)
        odir.mkdir()
        cmd = "/tests/test.sh"
        if patch is None:
            cmd = "/usr/local/bin/python3 -I /tests/crucible/judge.py --no-patch --out /logs/verifier"
        else:
            (pdir / "agent.patch").write_text(patch)
            if export_ok:
                (pdir / "export.ok").write_text("ok\n")
        envs = ["-e", f"CRUCIBLE_LAYER_TIMEOUT={timeout_env}"] if timeout_env else []
        r = subprocess.run(["docker", "run", "--rm", "--network", "none", "--label", "crucible.fixture=1", "--label", "crucible.kind=fixture",
                            *envs, "-v", f"{pdir}:/crucible_out:ro", "-v", f"{odir}:/logs/verifier",
                            verifier_image, "sh", "-c", f"{pre} {cmd}"], capture_output=True, text=True,
                           timeout=300)
        assert (odir / "reward.json").exists(), r.stdout + r.stderr
        reward = json.loads((odir / "reward.json").read_text())
        detail = json.loads((odir / "crucible_result.json").read_text())
        ev = ROOT / "build" / "evidence" / request.node.module.__name__.split(".")[-1]
        ev.mkdir(parents=True, exist_ok=True)
        n = len(list(ev.glob(f"{request.node.name}.*.json")))
        (ev / f"{request.node.name}.{n}.json").write_text(json.dumps(
            {"label": "FIXTURE", "pre": pre, "reward": reward, "detail": detail}, indent=1))
        return reward, detail
    return _run


@pytest.fixture
def overlay(tmp_path):
    """Build an overlay dir: start from a variant, then add/replace files."""
    def _mk(base_variant: str, files: dict[str, str] | None = None, append: dict[str, str] | None = None):
        d = tmp_path / ("ov_" + uuid.uuid4().hex[:8])
        shutil.copytree(VARIANTS / base_variant, d)
        for rel, txt in (files or {}).items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(txt)
        for rel, txt in (append or {}).items():
            p = d / rel
            p.write_text(p.read_text() + "\n" + txt)
        return d
    return _mk
