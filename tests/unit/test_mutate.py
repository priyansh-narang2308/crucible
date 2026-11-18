from crucible.holdout import DISCOVERY_OPERATORS, HOLDOUT_OPERATORS
from crucible.mutate import added_lines, mutants
from conftest import REPO, VARIANTS


def _src():
    return (REPO / "shop/cart.py").read_text(), (VARIANTS / "reference/shop/cart.py").read_text()


def test_mutants_only_touch_added_lines_and_sets_differ():
    base, ref = _src()
    lines = added_lines(base, ref)
    d = mutants(ref, lines, set(DISCOVERY_OPERATORS), "d")
    h = mutants(ref, lines, set(HOLDOUT_OPERATORS), "h")
    assert d and h
    assert {m.operator for m in d} <= DISCOVERY_OPERATORS
    assert {m.operator for m in h} <= HOLDOUT_OPERATORS
    assert all(m.line in lines for m in d + h)
    assert not ({m.source for m in d} & {m.source for m in h})
    assert any(m.description.startswith(">= -> >") for m in d)


def test_unicode_source_offsets_are_exact():
    # ast columns are UTF-8 byte offsets; 'é'/'€' before the operator used to shift the edit
    src = "def f(x):\n    note = 'prix en €, déjà'; return x >= 10 and 'é' != x\n"
    ms = mutants(src, {2}, {"relop_swap", "const_perturb"}, "u")
    descs = {m.description for m in ms}
    assert ">= -> > (operator 1)" in descs and "10 -> 11" in descs
    for m in ms:
        assert m.source.count("€") == 1 and "déjà" in m.source   # nothing else in the line moved
    ge = next(m for m in ms if m.description.startswith(">="))
    assert "return x > 10 and 'é' != x" in ge.source


def test_chained_comparison_mutates_each_operator_once():
    src = "def f(a, b, c):\n    return a < b <= c\n"
    ms = mutants(src, {2}, {"relop_swap"}, "c")
    bodies = sorted(m.source.splitlines()[1].strip() for m in ms)
    assert bodies == ["return a < b < c", "return a <= b <= c"]
    assert len({m.source for m in ms}) == len(ms)


def test_no_duplicate_mutants_and_partial_operator_not_matched():
    src = "def f(a, b):\n    if a <= b:\n        return a - -b\n    return a\n"
    ms = mutants(src, {2, 3}, {"relop_swap", "arith_swap", "bool_negate"}, "x")
    assert len({m.source for m in ms}) == len(ms)
    srcs = [m.source for m in ms]
    assert any("if a < b:" in t for t in srcs)
    assert any("return a + -b" in t for t in srcs)
    assert not any("<<" in t or "=<" in t for t in srcs)
