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
    assert any(m.description == ">= -> >" for m in d)
