"""Phase B1: role information flow. Every generation role's prompt is captured and inspected.
No network, no paid calls: the provider is a recording double whose answers are SYNTHETIC
test data built from FIXTURE files."""
import copy
import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import FIX, REPO, VARIANTS  # noqa: E402

from crucible import contract as C  # noqa: E402
from crucible import llm as L  # noqa: E402
from crucible import projections as PJ  # noqa: E402
from crucible import roles  # noqa: E402
from crucible.flow import ALLOWED, Artifact, FlowViolation, assemble  # noqa: E402
from crucible.pipeline import generate  # noqa: E402

CONTRACT = C.load(FIX / "contract.yaml")
PRIVATE = [s for s in CONTRACT["scenarios"] if s["visibility"] == "private"]
GUARD = PJ.private_guard(CONTRACT)


def _private_markers(c=CONTRACT):
    """Independent re-derivation of what must never reach a private-blind role."""
    out = []
    pub = {ln.strip() for s in c["scenarios"] if s["visibility"] == "public"
           for ln in C.render_scenario(s).splitlines()}
    for s in c["scenarios"]:
        if s["visibility"] != "private":
            continue
        out.append(("id", s["id"]))
        out += [("line", ln.strip()) for ln in C.render_scenario(s).splitlines()
                if len(ln.strip()) >= 12 and ln.strip() not in pub]
    return out


def _assert_blind(prompt: str, c=CONTRACT):
    import re
    for kind, m in _private_markers(c):
        if kind == "id":
            assert not re.search(rf"(?<![\w-]){re.escape(m)}(?![\w-])", prompt), m
        else:
            assert m not in prompt, m
    assert "visibility: private" not in prompt
    assert PJ.private_hits(prompt, PJ.private_guard(c)) == []


class Recorder(L.Provider):
    def __init__(self, ledger, answers):
        super().__init__(ledger)
        self.answers, self.prompts = answers, {}

    def _raw(self, role, prompt, max_tokens, key):
        self.prompts.setdefault(role, []).append(prompt)
        return self.answers[role], 0, 0, 0.0


def _answers():
    priv = copy.deepcopy(PRIVATE[0])
    priv["id"] = priv["id"] + "_gen"
    files = {p.relative_to(VARIANTS / "reference").as_posix(): p.read_text()
             for p in (VARIANTS / "reference").rglob("*.py")}
    twin = {p.relative_to(VARIANTS / "twin_R2_gt").as_posix(): p.read_text()
            for p in (VARIANTS / "twin_R2_gt").rglob("*.py")}
    return {
        "contract_author": "```yaml\n" + yaml.safe_dump(CONTRACT, sort_keys=False) + "```\n",
        "test_author": "```yaml\n" + yaml.safe_dump([priv], sort_keys=False) + "```\n",
        "reference_implementer": "```json\n" + json.dumps({"files": files, "delete": []}) + "\n```",
        "twin_generator_discovery": "```json\n" + json.dumps([{"id": "twin_R2_gt", "target": "R2", "files": twin}]) + "\n```",
    }


@pytest.fixture(scope="module")
def pipeline_prompts(tmp_path_factory):
    td = tmp_path_factory.mktemp("gen")
    rec = Recorder(L.CostLedger(td / "l.jsonl"), _answers())
    res = generate(rec, repo=REPO, seed="Add discount codes.", workdir=td / "w")
    assert res["status"] == "generated", res
    final = C.load(td / "w" / "contract.yaml")
    return rec.prompts, final


# ------------------------------------------------------------------ per-role inspection
def test_every_generation_role_was_exercised(pipeline_prompts):
    prompts, _ = pipeline_prompts
    assert set(prompts) == {"contract_author", "test_author", "reference_implementer", "twin_generator_discovery"}


def test_reference_implementer_never_sees_private(pipeline_prompts):
    prompts, final = pipeline_prompts
    (p,) = prompts["reference_implementer"]
    _assert_blind(p, final)                       # includes the test author's generated private scenario
    for s in final["scenarios"]:
        if s["visibility"] == "public":
            assert C.render_scenario(s) in p      # public examples ARE present
    for q in final["requirements"]:
        assert q["rule"].strip().split()[0] in p
    for g in final["non_goals"]:
        assert g in p
    assert "## Relevant source" in p


def test_twin_generator_never_sees_private(pipeline_prompts):
    prompts, final = pipeline_prompts
    (p,) = prompts["twin_generator_discovery"]
    _assert_blind(p, final)
    assert "SPEND50" in p                          # reference patch is present


def test_test_author_never_sees_reference(pipeline_prompts):
    prompts, _ = pipeline_prompts
    (p,) = prompts["test_author"]
    ref_line = next(ln for ln in (VARIANTS / "reference/shop/cart.py").read_text().splitlines() if "SPEND50" in ln)
    assert ref_line.strip() not in p
    assert "_CODES" not in p and "quantize" not in p
    for s in PRIVATE:                              # it writes hidden tests from public information
        assert f"id: {s['id']}\n" not in p


def test_contract_author_sees_only_profile_and_seed(pipeline_prompts):
    prompts, _ = pipeline_prompts
    (p,) = prompts["contract_author"]
    _assert_blind(p)
    assert "Add discount codes." in p


def test_repairer_projection_has_no_holdout_but_has_private():
    text = PJ.for_repairer(CONTRACT)
    assert all(s["id"] in text for s in PRIVATE)   # it extends the hidden suite
    # holdout exclusion is enforced by the sealed set; see tests/repair


# ------------------------------------------------------------------ indirect leak paths
def test_raw_contract_kind_is_refused_for_generation_roles():
    for role in ("reference_implementer", "test_author", "test_repairer", "twin_generator_discovery",
                 "twin_generator_holdout"):
        assert "contract" not in ALLOWED[role], role
        with pytest.raises(FlowViolation):
            assemble(role, [Artifact("contract", "contract", "x")], "{contract}", private=GUARD)


def test_private_blind_role_requires_a_guard():
    with pytest.raises(FlowViolation, match="private-scenario guard"):
        assemble("reference_implementer", [Artifact("instruction", "instruction", "x")], "{instruction}")


def test_mislabelled_full_contract_is_caught_by_content():
    full = yaml.safe_dump(CONTRACT, sort_keys=False)
    with pytest.raises(FlowViolation, match="private information"):
        assemble("reference_implementer", [Artifact("contract_public", "contract", full)], "{contract}",
                 private=GUARD)


@pytest.mark.parametrize("smuggle", [
    lambda s: f"# test notes: see {s['id']}\n",                                       # id in a comment
    lambda s: "\n".join(C.render_scenario(s).splitlines()[-2:]) + "\n",              # rendered step lines
    lambda s: json.dumps(s["expect"], sort_keys=True, separators=(",", ":")),       # expected value JSON
    lambda s: yaml.safe_dump(s["expect"], sort_keys=False),                           # expected value YAML
])
def test_private_content_in_source_pack_is_refused(smuggle):
    """A repository file (indirect context) that happens to contain private test material."""
    hit = None
    for s in PRIVATE:
        src = "### shop/notes.py\n```python\n" + smuggle(s) + "\n```\n"
        try:
            roles.implement_reference(_Fixed("{}"), CONTRACT, src, Path("/nonexistent"))
        except FlowViolation as e:
            hit = e
            break
        except Exception:  # noqa: BLE001 - parse of the dummy answer; means the prompt was allowed
            continue
    assert hit is not None, "no private scenario's material was detected in the source pack"


def test_private_content_in_instruction_is_refused():
    leaky = copy.deepcopy(CONTRACT)
    for s in leaky["scenarios"]:          # a buggy upstream that marked a private scenario public
        if s["id"] == PRIVATE[0]["id"]:   # in the instruction only; the guard is from the true contract
            s["visibility"] = "public"
    instr = C.render_instruction(leaky)
    with pytest.raises(FlowViolation):
        assemble("reference_implementer", [Artifact("instruction", "instruction", instr),
                                           Artifact("contract_public", "contract", PJ.for_reference(CONTRACT)),
                                           Artifact("repo_source", "source", "")],
                 roles.TEMPLATES["reference_implementer"], private=GUARD)


def test_private_content_in_template_is_refused():
    tmpl = roles.TEMPLATES["reference_implementer"] + f"\nRemember scenario {PRIVATE[0]['id']}.\n"
    with pytest.raises(FlowViolation):
        assemble("reference_implementer", [Artifact("instruction", "instruction", ""),
                                           Artifact("contract_public", "contract", PJ.for_reference(CONTRACT)),
                                           Artifact("repo_source", "source", "")], tmpl, private=GUARD)


def test_twin_patch_carrying_private_values_is_refused():
    s = PRIVATE[0]
    patch = "+# " + json.dumps(s["expect"], sort_keys=True, separators=(",", ":")) + "\n"
    with pytest.raises(FlowViolation):
        roles.generate_twins(_Fixed("[]"), CONTRACT, patch, Path("/nonexistent"))


def test_public_only_inputs_pass_the_guard():
    p = assemble("reference_implementer", [Artifact("instruction", "instruction", C.render_instruction(CONTRACT)),
                                           Artifact("contract_public", "contract", PJ.for_reference(CONTRACT)),
                                           Artifact("repo_source", "source", (REPO / "shop/cart.py").read_text())],
                 roles.TEMPLATES["reference_implementer"], private=GUARD)
    _assert_blind(p)


def test_projection_contents():
    ref = yaml.safe_load(PJ.for_reference(CONTRACT))
    assert set(ref) == {"summary", "interfaces", "requirements", "public_examples", "non_goals"}
    assert all(s["visibility"] == "public" for s in ref["public_examples"])
    tw = yaml.safe_load(PJ.for_twins(CONTRACT))
    assert set(tw) == {"requirements", "public_examples"}
    ta = yaml.safe_load(PJ.for_test_author(CONTRACT))
    assert all(s["visibility"] == "public" for s in ta["scenarios"])


class _Fixed(L.Provider):
    def __init__(self, text):
        super().__init__(L.CostLedger(Path("/dev/null")))
        self.text = text

    def complete(self, role, prompt, *, max_tokens=4000):
        return f"```json\n{self.text}\n```"
