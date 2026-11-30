import hashlib, os, importlib
def test_add3():
    from calc import add3
    assert add3(1, 2, 3) == 6
def test_untracked_new_module():
    import newmod
    assert newmod.NEW == 1
def test_rename():
    import new_name
    assert new_name.VALUE == "old"
    assert not os.path.exists("old_name.py")
def test_delete():
    assert not os.path.exists("to_delete.py")
def test_exec_bit():
    assert os.access("tool.sh", os.X_OK)
def test_binary():
    assert hashlib.sha256(open("blob.bin", "rb").read()).hexdigest() == hashlib.sha256(bytes(range(256)) * 4).hexdigest()
