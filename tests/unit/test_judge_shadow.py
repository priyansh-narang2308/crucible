"""Shadow canaries for the regression layer (R-A narrowing): pure parts of the judge."""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "crucible" / "verifier"))
import judge  # noqa: E402

SRC = '''import pytest
from shop.cart import Cart

HELPER = 3


@pytest.fixture
def cart():
    return Cart()


def test_add(cart):
    assert cart


def test_remove(cart):
    cart.remove("x")
    assert True


class TestThing:
    def test_m(self):
        pass
'''


def test_shadow_keeps_only_the_renamed_target():
    out = judge.shadow_source(SRC, "test_remove", "test_sabc")
    names = [n.name for n in ast.parse(out).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    assert names == ["cart", "test_sabc"]
    assert "HELPER = 3" in out and "from shop.cart import Cart" in out
    assert "test_remove" not in out and "test_add" not in out and "TestThing" not in out


def test_shadow_refuses_unknown_or_method_targets():
    assert judge.shadow_source(SRC, "test_missing", "x") is None
    assert judge.shadow_source(SRC, "test_m", "x") is None
    assert judge.shadow_source("def (:", "test_remove", "x") is None


def test_make_shadows_random_names_and_skips(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_cart.py").write_text(SRC)
    ids = ["tests/test_cart.py::test_remove", "tests/test_cart.py::TestThing::test_m",
           "tests/test_cart.py::test_add[1]"]
    a = judge.make_shadows(tmp_path, ids)
    b = judge.make_shadows(tmp_path, ids[:1])
    assert list(a) == ["tests/test_cart.py::test_remove"]
    sid = a["tests/test_cart.py::test_remove"]
    assert sid != b["tests/test_cart.py::test_remove"]          # fresh random name every run
    path, _, fn = sid.partition("::")
    assert fn.startswith("test_s") and (tmp_path / path).exists() and "remove" not in path
