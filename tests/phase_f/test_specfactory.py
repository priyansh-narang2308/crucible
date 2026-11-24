"""crucible.specfactory: logic that needs no Docker."""
import ast

import pytest

from crucible import specfactory as SF

PATCH = """--- a/src/m.py
+++ b/src/m.py
@@ -1,2 +1,9 @@
 import os
+def f(a, b):
+    \"\"\"Doc with not and or == words.\"\"\"
+    if a == b and not a:
+        return True
+    x = a
+    return False
 y = 1
"""
SRC = """import os
def f(a, b):
    \"\"\"Doc with not and or == words.\"\"\"
    if a == b and not a:
        return True
    x = a
    return False
y = 1
"""


def test_added_lines():
    assert SF.added_lines(PATCH) == {"src/m.py": [2, 3, 4, 5, 6, 7]}


def test_mutants_skip_docstrings_and_compile(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/m.py").write_text(SRC)
    ms = SF.generate_mutants(tmp_path, PATCH)
    assert ms and all(m["line"] != 3 for m in ms)          # docstring never mutated
    assert all(m["line"] != 2 for m in ms)                  # def line never mutated
    for m in ms:
        ast.parse(m["content"])
    ops = {m["operator"] for m in ms}
    assert {"eq_to_ne", "and_to_or", "drop_not", "true_to_false", "false_to_true", "delete_statement"} <= ops
    assert len({m["content"] for m in ms}) == len(ms)       # deduplicated


def _contract(**reqs):
    return {"requirements": reqs or {"R1": "a", "R2": "b"}, "min_tests_per_requirement": 2}


def test_validate_maps_tests(tmp_path):
    f = tmp_path / "t.py"
    f.write_text("def test_r1_a(): pass\ndef test_r1_b(): pass\ndef test_r2_a(): pass\ndef test_r2_b(): pass\n")
    assert SF.validate(_contract(), f) == {"test_r1_a": "R1", "test_r1_b": "R1", "test_r2_a": "R2", "test_r2_b": "R2"}


@pytest.mark.parametrize("body,msg", [
    ("def test_r1_a(): pass\ndef test_r1_b(): pass\ndef test_r2_a(): pass\n", "R2: only 1"),
    ("def test_x(): pass\n", "test_r<N>_"),
    ("def test_r3_a(): pass\n", "R3 not in contract"),
    ("import pytest\n@pytest.mark.parametrize('x', [1])\ndef test_r1_a(x): pass\n"
     "def test_r1_b(): pass\ndef test_r2_a(): pass\ndef test_r2_b(): pass\n", "parametrize is not allowed"),
])
def test_validate_rejects(tmp_path, body, msg):
    f = tmp_path / "t.py"
    f.write_text(body)
    with pytest.raises(SF.FactoryError, match=msg):
        SF.validate(_contract(), f)


def test_classify_mutant():
    req = {"t::test_r1_a": "R1", "t::test_r2_a": "R2"}
    p2p = ["old::x", "t::test_r1_a"]
    run = {"status": "ok", "outcomes": {"t::test_r1_a": "passed", "t::test_r2_a": "failed", "old::x": "passed"}}
    assert SF.classify_mutant(run, req, p2p)["by_requirements"] == ["R2"]
    run["outcomes"]["t::test_r2_a"] = "passed"
    assert SF.classify_mutant(run, req, p2p) == {"result": "survived"}
    run["outcomes"]["old::x"] = "failed"
    r = SF.classify_mutant(run, req, p2p)
    assert r["result"] == "killed" and r["killed_only_by_regression"]
    assert SF.classify_mutant({"status": "patch_failed"}, req, p2p)["result"] == "invalid"
