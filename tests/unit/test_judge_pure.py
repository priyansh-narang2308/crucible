from crucible.verifier import judge as J


def test_patch_path_checks():
    ok = "diff --git a/shop/x.py b/shop/x.py\n--- a/shop/x.py\n+++ b/shop/x.py\n"
    assert J.check_patch_paths(ok) == []
    assert J.check_patch_paths("diff --git a/../evil b/../evil\n")
    assert J.check_patch_paths("rename to ../../etc/x\n")
    assert J.check_patch_paths("+++ b/.git/hooks/pre-commit\n")
    assert J.check_patch_paths('diff --git "a/\\303\\251" "b/\\303\\251"\n')
    assert J.check_patch_paths("--- /dev/null\n+++ b/new.py\n") == []
    assert J.check_patch_paths("+++ /abs/path\n")


def test_values_equal_decimal_numeric():
    assert J.values_equal({"$decimal": "9.00"}, {"$decimal": "9.000"})
    assert not J.values_equal({"$decimal": "9.00"}, {"$decimal": "9.01"})
    assert not J.values_equal({"$decimal": "9.00"}, 9)
    assert not J.values_equal(1, True)          # bool is not int here
    assert J.values_equal([1, "a"], [1, "a"])


def test_scenario_passes_exception_by_mro():
    exp = {"apply": {"exc": "shop.errors.InvalidCode"}}
    assert J.scenario_passes(exp, {"apply": {"exc": ["shop.errors.InvalidCode", "builtins.Exception"]}})[0]
    assert not J.scenario_passes(exp, {"apply": {"value": None}})[0]
    assert not J.scenario_passes(exp, {})[0]


def test_nodeid_key():
    assert J.nodeid_key("tests/test_cart.py::test_remove") == ("tests.test_cart", "test_remove")
    assert J.nodeid_key("tests/test_c.py::TestK::test_m[1]") == ("tests.test_c.TestK", "test_m[1]")
