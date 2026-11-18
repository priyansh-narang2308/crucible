"""Record the FIXTURE repair cassette (offline, no model, no API cost).

Runs the real certification + repair loop against the Docker fixture verifier with
ScriptedProvider, which answers from fixtures/minishop/repair/scripted_answers.yaml (SYNTHETIC,
hand-written) and records each (prompt -> answer) pair into fixtures/minishop/repair/cassette.json.
Tests then replay that cassette with ReplayProvider; a changed prompt is a ReplayMiss.

    uv run python scripts/record_repair_cassette.py
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))


def main() -> int:
    from conftest import FIX, REPO, VARIANTS
    from crucible import contract as C
    from crucible import llm as L
    from crucible.certify import certify
    from crucible.cli import docker_rebuilder
    from crucible.judgerun import DockerJudge, build_verifier_image
    from crucible.package import build_task

    contract = C.load(FIX / "contract.yaml")
    task = build_task(ROOT / "build" / "repair-record" / "task", name="crucible-fixture/minishop-repair",
                      repo=REPO, reference_overlay=VARIANTS / "reference", contract=contract,
                      regression_ids=["tests/test_cart.py::test_remove"], layer_timeout=20)
    img = build_verifier_image(task, "crucible-fixture-repair:rec", kind="fixture")
    cas = FIX / "repair" / "cassette.json"
    if cas.exists():
        cas.unlink()
    answers = yaml.safe_load((FIX / "repair" / "scripted_answers.yaml").read_text())
    prov = L.ScriptedProvider(L.CostLedger(ROOT / "build" / "repair-record" / "ledger.jsonl"), answers,
                              L.Cassette(cas))
    cert = certify(task_dir=task, contract=contract, review=yaml.safe_load((FIX / "review.yaml").read_text()),
                   repo=task / "environment" / "repo", reference_overlay=VARIANTS / "reference", twins={},
                   mutation_files=["shop/cart.py"], judge=DockerJudge(img["tag"], timeout_env=20, kind="fixture"),
                   workdir=ROOT / "build" / "repair-record", seed=20261118, label="FIXTURE",
                   repair={"llm": prov, "author_id": "scripted:repair-fixture", "rebuild": docker_rebuilder(task, ROOT / "build" / "repair-record" / "builds",
                                                                    "crucible-fixture-repair", "fixture", 20)})
    print(yaml.safe_dump({"decision": cert["repair"]["decision"],
                          "iterations": [{k: it.get(k) for k in ("iteration", "survivors_before", "accepted",
                                                                 "rejected", "survivors_after", "decision")}
                                         for it in cert["repair"]["iterations"]]}, sort_keys=False))
    left = {k: v for k, v in prov.answers.items() if v}
    print("unused scripted answers:", left or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
