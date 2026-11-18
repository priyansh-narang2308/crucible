"""Run the packaged verifier image on a patch exactly as Harbor's separate verifier would
(no network, patch dir read-only). Used for generation-time certification."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path


def build_verifier_image(task_dir: Path, tag: str) -> str:
    subprocess.run(["docker", "build", "-q", "--label", "crucible.fixture=1", "-t", tag,
                    str(task_dir / "tests")], check=True, capture_output=True)
    return tag


class DockerJudge:
    def __init__(self, image: str, timeout_env: int | None = None):
        self.image, self.timeout_env = image, timeout_env

    def __call__(self, patch: str | None) -> tuple[dict, dict]:
        with tempfile.TemporaryDirectory() as td:
            pdir, odir = Path(td) / "p", Path(td) / "o"
            pdir.mkdir(); odir.mkdir()
            if patch is None:
                cmd = "/usr/local/bin/python3 -I /tests/crucible/judge.py --no-patch --out /logs/verifier"
            else:
                (pdir / "agent.patch").write_text(patch)
                (pdir / "export.ok").write_text("ok\n")
                cmd = "/tests/test.sh"
            env = ["-e", f"CRUCIBLE_LAYER_TIMEOUT={self.timeout_env}"] if self.timeout_env else []
            r = subprocess.run(["docker", "run", "--rm", "--network", "none", "--label", "crucible.fixture=1",
                                *env, "-v", f"{pdir}:/crucible_out:ro", "-v", f"{odir}:/logs/verifier",
                                self.image, "sh", "-c", cmd], capture_output=True, text=True, timeout=600)
            if not (odir / "reward.json").exists():
                raise RuntimeError(f"judge produced no reward: {r.stdout[-2000:]} {r.stderr[-2000:]}")
            return (json.loads((odir / "reward.json").read_text()),
                    json.loads((odir / "crucible_result.json").read_text()))
