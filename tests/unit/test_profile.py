"""P1 profiler: static detection on synthetic repositories (no Docker, no network)."""
import pytest

from crucible.profile import (ProfileError, _parse_baseline_junit, classify_baseline, profile_static,
                              resolve_requirements)


def _mk(root, files):
    for rel, txt in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt)
    return root


def test_src_layout_pep621_pytest(tmp_path):
    r = _mk(tmp_path, {
        "pyproject.toml": '[project]\nname="acme"\nversion="2.3.1"\nrequires-python=">=3.11"\n'
                          'dependencies=["fastapi>=0.110","pydantic==2.7.0"]\n'
                          '[project.optional-dependencies]\ntest=["pytest","pytest-asyncio"]\n'
                          '[build-system]\nrequires=["hatchling"]\nbuild-backend="hatchling.build"\n'
                          '[tool.pytest.ini_options]\ntestpaths=["tests"]\n',
        "src/acme/__init__.py": "", "src/acme/core.py": "def f():\n    return 1\n",
        "src/acme/api.py": "from acme.core import f\nfrom acme import core\n",
        "tests/test_core.py": "from acme.core import f\n\ndef test_f():\n    assert f() == 1\n"})
    p = profile_static(r)
    assert p.language == "python" and p.dependency_manager == "pep621"
    assert p.import_roots == ["src"] and p.packages == ["acme"]
    assert p.frameworks == ["fastapi", "pydantic"] and p.test_framework == "pytest"
    assert p.test_paths == ["tests"] and p.version == "2.3.1" and p.requires_python == ">=3.11"
    assert p.build_backend == "hatchling.build" and p.build_command == ["python", "-m", "build"]
    assert p.pytest_plugins_required == ["pytest-asyncio"] and any("R-G" in w for w in p.warnings)
    assert p.important_modules[0]["module"] == "acme.core"   # most imported
    req, _ = resolve_requirements(r, p)
    assert "fastapi>=0.110" in req and "acme" not in req.split()


def test_requirements_txt_drops_self_install(tmp_path):
    r = _mk(tmp_path, {"requirements.txt": "-e .\nrequests==2.32.3\n-r extra.txt\n", "extra.txt": "attrs\n",
                       "requirements-dev.txt": "pytest==8.3.3\n", "app/__init__.py": "__version__ = '0.4'\n",
                       "app/m.py": "", "tests/test_m.py": "def test_x():\n    pass\n"})
    p = profile_static(r)
    assert p.dependency_manager == "pip-requirements" and p.import_roots == ["."]
    assert "requests==2.32.3" in p.dependencies and "attrs" in p.dependencies
    assert "pytest==8.3.3" in p.test_dependencies and p.version == "0.4"
    assert any("never installed" in w for w in p.warnings)
    assert "requirements.txt" in p.lockfiles


def test_poetry_unittest_and_requirements_flags(tmp_path):
    r = _mk(tmp_path, {"pyproject.toml": '[tool.poetry]\nname="x"\nversion="1.0"\n'
                                         '[tool.poetry.dependencies]\npython="^3.11"\ndjango="^5.0"\n',
                       "x/__init__.py": "", "x/tests/test_a.py": "import unittest\n",
                       "setup.py": "from setuptools import Extension\next_modules=[Extension('a',['a.c'])]\n",
                       "docker-compose.yml": "services: {}\n"})
    p = profile_static(r)
    assert p.dependency_manager == "poetry" and "django>=5.0" in p.dependencies
    assert p.test_framework == "unittest" and p.frameworks == ["django"]
    assert any("C extensions" in x for x in p.execution_requirements)
    assert any("docker-compose" in x for x in p.execution_requirements)
    assert any("without lockfile" in w for w in p.warnings)


def test_non_python_repo_refused(tmp_path):
    _mk(tmp_path, {"index.js": "console.log(1)\n"})
    with pytest.raises(ProfileError):
        profile_static(tmp_path)


def test_baseline_classification_flaky_and_stable(tmp_path):
    _mk(tmp_path, {"tests/test_a.py": ""})
    j = lambda fail: (f'<testsuites><testsuite tests="3"><testcase classname="tests.test_a" name="test_ok"/>'
                      f'<testcase classname="tests.test_a" name="test_flaky">{"<failure/>" if fail else ""}</testcase>'
                      f'<testcase classname="tests.test_a" name="test_bad"><error/></testcase></testsuite></testsuites>').encode()
    res = classify_baseline([_parse_baseline_junit(j(False)), _parse_baseline_junit(j(True)),
                             _parse_baseline_junit(j(False))], tmp_path)
    assert res["stable_pass"] == ["tests/test_a.py::test_ok"]
    assert res["flaky"] == ["tests/test_a.py::test_flaky"]
    assert res["stable_fail"] == ["tests/test_a.py::test_bad"]
