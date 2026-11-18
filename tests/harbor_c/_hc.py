"""Phase C Harbor integration tests. Every trial here is a REAL `harbor` 0.26.0 job (oracle or
nop agents only; no model). Nothing in this directory fabricates a Harbor result: the only
hand-made result dicts live in tests/unit/test_harborx_unit.py and are labelled as such.

Each test file is one category and can be run on its own; shared state is built once per
pytest session under build/phase-c/pytest/."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


def docker_ok():
    import shutil
    import subprocess
    return bool(shutil.which("docker")) and subprocess.run(["docker", "info"], capture_output=True).returncode == 0

pytestmark = [pytest.mark.harbor, pytest.mark.docker]
WORK = ROOT / "build" / "phase-c" / os.environ.get("CRUCIBLE_PHASE_C_RUN", "pytest")


def _need_docker():
    if not docker_ok():
        pytest.skip("docker not available")


@pytest.fixture(scope="session")
def built():
    _need_docker()
    import run_phase_c_harbor as R
    task, man, contract = R.build_depquota(WORK, WORK.name)
    return {"task": task, "manifest": man, "contract": contract}


@pytest.fixture(scope="session")
def evidence(built):
    """oracle, nop, repeats, wrong-twin solution and a Harbor-native regrade."""
    import run_phase_c_harbor as R
    from crucible.harborx import workflow
    strict = workflow.modified_verifier_copy(built["task"], WORK / "tasks-regrade" / "depquota", R.stricter_verifier)
    return workflow.run_checks(built["task"], WORK, prefix="t", lint=built["manifest"]["lint"],
                               extra_solutions=("twin_R2_gt",), regrade_with=strict)


@pytest.fixture(scope="session")
def experiments(built):
    import run_phase_c_experiments as E
    cache = {}

    def get(name):
        if name not in cache:
            f = WORK / "experiments" / f"{name}.json"
            fn = {"invalid-reward": lambda: E.exp_invalid_reward(WORK, built["task"]),
                  "timeouts": lambda: E.exp_timeouts(WORK, built["task"]),
                  "network": lambda: E.exp_network(WORK, built["task"]),
                  "resources": lambda: E.exp_resources(WORK, built["task"]),
                  "dataset": lambda: E.exp_dataset(WORK, built["task"], _minishop())}[name]
            r = fn()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(r, indent=1, default=str))
            cache[name] = r
        return cache[name]
    return get


def _minishop():
    other = WORK / "tasks" / "minishop"
    if not other.exists():
        from crucible import contract as C
        from crucible.harborx import factory
        fx = ROOT / "fixtures" / "minishop"
        factory.build_harbor_task(other, name="crucible/minishop-fixture", repo=fx / "repo",
                                  reference_overlay=fx / "variants" / "reference",
                                  contract=C.load(fx / "contract.yaml"),
                                  regression_ids=["tests/test_cart.py::test_add_and_subtotal",
                                                  "tests/test_cart.py::test_add_same_sku_accumulates",
                                                  "tests/test_cart.py::test_remove",
                                                  "tests/test_cart.py::test_qty_must_be_positive"],
                                  run_id=WORK.name, lint_dir=WORK / "lint", label="FIXTURE")
    return other


def gate(ev, name):
    return next(g for g in ev["gates"] if g["name"] == name)


def trial(job):
    (t,) = job["trials"]
    return t
