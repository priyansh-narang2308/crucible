"""Requirement-targeted wrong twins (Phase D).

A twin is the reference overlay with ONE deliberate, requirement-specific defect. Specs are
data: (twin_id, target requirement, file, exact old text, new text, rationale). Generation is
deterministic and refuses a spec whose `old` text is not found exactly once, so a twin can
never silently equal the reference.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path


class TwinSpecError(ValueError):
    pass


@dataclass(frozen=True)
class TwinSpec:
    twin_id: str
    target: str
    file: str
    old: str
    new: str
    rationale: str
    population: str = "discovery"   # discovery | holdout


def generate(reference_overlay: Path, specs: list[TwinSpec], out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for s in specs:
        src = (reference_overlay / s.file).read_text()
        n = src.count(s.old)
        if n != 1:
            raise TwinSpecError(f"{s.twin_id}: anchor found {n} times in {s.file}")
        dst = out_dir / s.twin_id
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(reference_overlay, dst)
        mutated = src.replace(s.old, s.new)
        if mutated == src:
            raise TwinSpecError(f"{s.twin_id}: mutation is a no-op")
        (dst / s.file).write_text(mutated)
        manifest.append({**asdict(s), "sha256": hashlib.sha256(mutated.encode()).hexdigest()})
    (out_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2))
    return {"n": len(manifest), "twins": manifest}


def load_specs(path: Path) -> list[TwinSpec]:
    return [TwinSpec(**d) for d in json.loads(path.read_text())]
