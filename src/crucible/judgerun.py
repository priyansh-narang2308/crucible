"""Run the packaged verifier image on a patch exactly as Harbor's separate verifier would
(no network, patch dir read-only). Used for generation-time certification."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path


KINDS = ("fixture", "production", "experiment")


def labels(kind: str) -> list[str]:
    """`crucible.fixture=1` marks genuine fixture images only (safe for fixture cleanup);
    every image/container also carries `crucible.kind`."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}; expected one of {KINDS}")
    out = ["--label", f"crucible.kind={kind}"]
    if kind == "fixture":
        out += ["--label", "crucible.fixture=1"]
    return out


def build_verifier_image(task_dir: Path, tag: str, kind: str = "production") -> dict:
    subprocess.run(["docker", "build", "-q", *labels(kind), "-t", tag, str(task_dir / "tests")],
                   check=True, capture_output=True)
    iid = subprocess.run(["docker", "image", "inspect", "-f", "{{.Id}}", tag], check=True,
                         capture_output=True, text=True).stdout.strip()
    return {"tag": tag, "image_id": iid, "kind": kind}


class DockerJudge:
    def __init__(self, image: str, timeout_env: int | None = None, kind: str = "production"):
        self.image, self.timeout_env, self.kind = image, timeout_env, kind
        self.labels = labels(kind)
        self.image_id = subprocess.run(["docker", "image", "inspect", "-f", "{{.Id}}", image],
                                       capture_output=True, text=True).stdout.strip() or "unknown"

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
            r = subprocess.run(["docker", "run", "--rm", "--network", "none", *self.labels,
                                *env, "-v", f"{pdir}:/crucible_out:ro", "-v", f"{odir}:/logs/verifier",
                                self.image, "sh", "-c", cmd], capture_output=True, text=True, timeout=600)
            if not (odir / "reward.json").exists():
                raise RuntimeError(f"judge produced no reward: {r.stdout[-2000:]} {r.stderr[-2000:]}")
            return (json.loads((odir / "reward.json").read_text()),
                    json.loads((odir / "crucible_result.json").read_text()))
