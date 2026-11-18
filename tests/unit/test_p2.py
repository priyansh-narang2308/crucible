"""P2 product layer: budget guard, cost ledger, offline replay, flow-gated roles, pipeline,
review log, report and CLI. No network and no paid calls: the "live" provider here talks to a
local fake client, and every response is a SYNTHETIC test double built from FIXTURE files."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from crucible import contract as C
from crucible import llm as L
from crucible import roles
from crucible.flow import FlowViolation
from crucible.pipeline import generate
from crucible.review import ReviewError, ReviewLog
from conftest import FIX, REPO, VARIANTS

PRICING = '[pricing."claude-sonnet-5-5"]\ninput_per_mtok = 1.0\noutput_per_mtok = 2.0\n'


# ---------------------------------------------------------------- budget guard
def test_no_budget_file_refuses(tmp_path):
    with pytest.raises(L.BudgetError, match="no budget file"):
        L.Budget.load(tmp_path / "budget.toml")


def test_budget_needs_positive_cap_and_prices(tmp_path):
    b = tmp_path / "budget.toml"
    b.write_text("max_usd = 0\n")
    with pytest.raises(L.BudgetError):
        L.Budget.load(b)
    b.write_text("max_usd = 1.0\n")
    bud = L.Budget.load(b)
    with pytest.raises(L.BudgetError, match="no pricing"):
        L.AnthropicProvider(L.CostLedger(tmp_path / "l.jsonl"), bud, client=object())


class FakeClient:
    """Stands in for anthropic.Anthropic(); returns scripted text per call."""
    def __init__(self, answers):
        self.answers, self.calls = list(answers), 0
        self.messages = self

    def stream(self, **kw):
        self.calls += 1
        text = self.answers.pop(0)
        msg = SimpleNamespace(content=[SimpleNamespace(type="text", text=text)],
                              usage=SimpleNamespace(input_tokens=1000, output_tokens=500))
        class S:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def get_final_message(s): return msg
        return S()


def test_guard_aborts_before_crossing_cap(tmp_path):
    b = tmp_path / "budget.toml"
    b.write_text("max_usd = 0.01\nper_call_max_output_tokens = 1000\n" + PRICING)
    led = L.CostLedger(tmp_path / "l.jsonl")
    fc = FakeClient(["a", "b", "c", "d", "e"])
    prov = L.AnthropicProvider(led, L.Budget.load(b), client=fc)
    n = 0
    with pytest.raises(L.BudgetError, match="aborting before the call"):
        for _ in range(5):
            prov.complete("contract_author", "x" * 300)
            n += 1
    assert fc.calls == n and led.spent_usd() <= 0.01   # never crossed; refused call never sent
    assert led.entries()[0]["usd"] == pytest.approx(0.002)


def test_record_then_replay_offline(tmp_path):
    b = tmp_path / "budget.toml"
    b.write_text("max_usd = 1.0\n" + PRICING)
    cas = L.Cassette(tmp_path / "cassette.json")
    live = L.AnthropicProvider(L.CostLedger(tmp_path / "live.jsonl"), L.Budget.load(b), cassette=cas,
                               client=FakeClient(["hello"]))
    assert live.complete("seed_role", "prompt") == "hello"
    rep_led = L.CostLedger(tmp_path / "replay.jsonl")
    rep = L.ReplayProvider(rep_led, L.Cassette(tmp_path / "cassette.json"))
    assert rep.complete("seed_role", "prompt") == "hello"
    assert rep_led.spent_usd() == 0 and rep_led.entries()[0]["live"] is False
    with pytest.raises(L.ReplayMiss):
        rep.complete("seed_role", "different prompt")


# ---------------------------------------------------------------- roles + pipeline (synthetic doubles)
def _fixture_answers():
    contract = C.load(FIX / "contract.yaml")
    priv = copy.deepcopy(next(s for s in contract["scenarios"] if s["visibility"] == "private"))
    priv["id"] = priv["id"] + "_gen"
    files = {p.relative_to(VARIANTS / "reference").as_posix(): p.read_text()
             for p in (VARIANTS / "reference").rglob("*.py")}
    twin = {p.relative_to(VARIANTS / "twin_R2_gt").as_posix(): p.read_text()
            for p in (VARIANTS / "twin_R2_gt").rglob("*.py")}
    return {
        "contract_author": "```yaml\n" + yaml.safe_dump(contract, sort_keys=False) + "```\n",
        "test_author": "```yaml\n" + yaml.safe_dump([priv], sort_keys=False) + "```\n",
        "reference_implementer": "```json\n" + json.dumps({"files": files, "delete": []}) + "\n```",
        "twin_generator_discovery": "```json\n" + json.dumps([{"id": "twin_R2_gt", "target": "R2", "files": twin}]) + "\n```",
    }


class Scripted(L.Provider):
    def __init__(self, ledger, answers, prompts):
        super().__init__(ledger)
        self.answers, self.prompts = answers, prompts

    def _raw(self, role, prompt, max_tokens, key):
        self.prompts[role] = prompt
        return self.answers[role], 0, 0, 0.0


def test_pipeline_generates_inputs_and_test_author_never_sees_reference(tmp_path):
    prompts = {}
    res = generate(Scripted(L.CostLedger(tmp_path / "l.jsonl"), _fixture_answers(), prompts),
                   repo=REPO, seed="Add discount codes.", workdir=tmp_path / "gen")
    assert res["status"] == "generated", res
    assert res["stages"]["twins"] == ["twin_R2_gt"]
    assert (tmp_path / "gen" / "reference" / "shop" / "cart.py").exists()
    tw = yaml.safe_load((tmp_path / "gen" / "twins.yaml").read_text())
    assert tw["twins"]["twin_R2_gt"]["reviewed"] is False          # generated twins are not witnesses
    ref_line = next(ln for ln in (VARIANTS / "reference/shop/cart.py").read_text().splitlines() if "SPEND50" in ln)
    assert ref_line.strip() not in prompts["test_author"]
    priv_ids = [x["id"] for x in C.load(FIX / "contract.yaml")["scenarios"] if x["visibility"] == "private"]
    assert priv_ids and not any(f"id: {i}\n" in prompts["test_author"] for i in priv_ids)  # public examples only


def test_role_output_is_strict(tmp_path):
    a = _fixture_answers()
    a["reference_implementer"] = '```json\n{"files": {"../../etc/passwd": "x"}}\n```'
    res = generate(Scripted(L.CostLedger(tmp_path / "l.jsonl"), a, {}), repo=REPO, seed="s", workdir=tmp_path / "g")
    assert res["status"] == "failed" and "unsafe path" in res["stages"]["error"]
    with pytest.raises(roles.RoleOutputError):
        roles._block("```yaml\na: 1\n```\n```yaml\nb: 2\n```", "yaml")


def test_roles_cannot_receive_forbidden_kinds():
    from crucible.flow import Artifact, assemble
    with pytest.raises(FlowViolation):
        assemble("test_author", [Artifact("reference_patch", "reference", "diff")], roles.TEMPLATES["test_author"])


# ---------------------------------------------------------------- review log
def test_review_log_chain_fold_and_tamper(tmp_path):
    c = C.load(FIX / "contract.yaml")
    log = ReviewLog(tmp_path / "r.jsonl")
    log.record(contract=c, who="alice", action="scenario_verdict", scenario="S2a", verdict="agree")
    log.record(contract=c, who="alice", action="twin_review", twin="twin_R2_gt",
               verdict="wrong_as_targeted")
    log.record(contract=c, who="bob", action="survivor_adjudication", item="d-cart-x", verdict="permitted")
    r = log.to_review(c)
    assert r["verdicts"]["S2a"]["verdict"] == "agree" and "independent" not in r["reviewer"]
    assert log.reviewed_twins(c) == {"twin_R2_gt"} and log.adjudications(c) == {"d-cart-x": "permitted"}
    lines = (tmp_path / "r.jsonl").read_text().splitlines()
    lines[0] = lines[0].replace("alice", "mallory")
    (tmp_path / "r.jsonl").write_text("\n".join(lines) + "\n")
    with pytest.raises(ReviewError, match="chain broken"):
        log.entries()
    with pytest.raises(ReviewError):
        ReviewLog(tmp_path / "x.jsonl").record(contract=c, who="", action="note")
    with pytest.raises(ReviewError, match="computed"):
        ReviewLog(tmp_path / "x.jsonl").record(contract=c, who="alice", action="note", independent=True)


# ---------------------------------------------------------------- report + CLI
def _latest_cert():
    root = Path(__file__).resolve().parents[2] / "build" / "evidence" / "certify" / "runs"
    certs = sorted(root.glob("*/certificate.json"), key=lambda p: p.stat().st_mtime)
    if not certs:
        pytest.skip("no fixture certificate yet (run tests/security first)")
    return json.loads(certs[-1].read_text())


def test_report_from_fixture_certificate(tmp_path):
    from crucible import report as RP
    rep = RP.build([_latest_cert()], {"calls": 0, "live_usd": 0})
    assert rep["tasks"][0]["task_status"] in ("WEAK", "NOT_RUN") and rep["caveat"]   # never CERTIFIED
    j, m = RP.write(rep, tmp_path)
    assert "R-A" in m.read_text() and json.loads(j.read_text())["n_tasks"] == 1


def test_cli_generate_refuses_without_budget(tmp_path, monkeypatch):
    from crucible.cli import main
    monkeypatch.chdir(tmp_path)
    (tmp_path / "seed.md").write_text("x")
    with pytest.raises(L.BudgetError):
        main(["generate", "--repo", str(REPO), "--seed", "seed.md", "--workdir", "w"])


def test_cli_review_and_report(tmp_path):
    from crucible.cli import main
    assert main(["review", "--log", str(tmp_path / "r.jsonl"), "--contract", str(FIX / "contract.yaml"),
                 "--who", "UNASSIGNED-1", "--action", "note", "--data", '{"text": "ok"}']) == 0
    cert = tmp_path / "c.json"
    cert.write_text(json.dumps(_latest_cert()))
    assert main(["report", "--cert", str(cert), "--out", str(tmp_path / "rep")]) == 0
    assert (tmp_path / "rep" / "report.md").exists()
