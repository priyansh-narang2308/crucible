"""P1: a src-layout repository with declared dependencies, packaged and judged through the real
verifier image. Proves (a) dependencies (never the project) are installed in both images and
(b) the runner and pytest launcher need the profiled import roots. FIXTURE-derived."""
import json
import shutil
import subprocess

import pytest

from crucible.judgerun import DockerJudge, build_verifier_image
from crucible.package import build_task, make_patch
from crucible.profile import profile_static
from conftest import REGRESSION_IDS, REPO, ROOT, VARIANTS, docker_ok

pytestmark = pytest.mark.docker


@pytest.fixture(scope="module")
def src_repo(tmp_path_factory):
    d = tmp_path_factory.mktemp("srclayout") / "repo"
    (d / "src").mkdir(parents=True)
    shutil.copytree(REPO / "shop", d / "src" / "shop")
    shutil.copytree(REPO / "tests", d / "tests")
    (d / "pyproject.toml").write_text('[project]\nname="minishop"\nversion="0.0.1"\ndependencies=["pyyaml==6.0.2"]\n')
    g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
    subprocess.run(g + ["init", "-q"], cwd=d, check=True)
    subprocess.run(g + ["add", "-A"], cwd=d, check=True)
    subprocess.run(g + ["commit", "-qm", "src layout"], cwd=d, check=True)
    ov = d.parent / "ref_overlay"
    (ov / "src").mkdir(parents=True)
    shutil.copytree(VARIANTS / "reference" / "shop", ov / "src" / "shop")
    return d, ov


def _pkg(src_repo, contract, roots, name):
    d, ov = src_repo
    out = ROOT / "build" / f"fixture-srclayout-{name}"
    t = build_task(out, name=f"crucible-fixture/srclayout-{name}", repo=d, reference_overlay=ov,
                   contract=contract, regression_ids=REGRESSION_IDS, requirements="pyyaml==6.0.2\n",
                   import_roots=roots, layer_timeout=20)
    img = build_verifier_image(t, f"crucible-fixture-srclayout-{name}:test", kind="fixture")
    return t, DockerJudge(img["tag"], timeout_env=20, kind="fixture")


def test_profile_detects_src_root(src_repo):
    p = profile_static(src_repo[0])
    assert p.import_roots == ["src"] and p.packages == ["shop"] and "pyyaml==6.0.2" in p.dependencies


def test_src_layout_with_import_roots(src_repo, contract):
    if not docker_ok():
        pytest.skip("docker not available")
    t, judge = _pkg(src_repo, contract, ("src",), "roots")
    base = t / "environment" / "repo"
    assert (t / "tests" / "requirements.crucible.txt").read_text() == "pyyaml==6.0.2\n"
    assert "requirements.crucible.txt" in (t / "environment" / "Dockerfile").read_text()
    ref_r, ref_d = judge(make_patch(base, src_repo[1]))
    base_r, _ = judge(None)
    assert ref_r["reward"] == 1, json.dumps(ref_d.get("regression", {}), indent=1)[:3000]
    assert base_r["reward"] == 0
    prov = json.loads((t / "evidence" / "provenance.json").read_text())
    assert prov["repository"]["commit"] and prov["environment"]["requirements_sha256"]


def test_src_layout_without_import_roots_fails(src_repo, contract):
    if not docker_ok():
        pytest.skip("docker not available")
    t, judge = _pkg(src_repo, contract, (".",), "noroots")
    r, d = judge(make_patch(t / "environment" / "repo", src_repo[1]))
    assert r["reward"] == 0   # shop is not importable from the repo root: roots are required
