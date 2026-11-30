"""Registers the shared Phase C fixtures defined in _hc.py."""
import importlib.util
import sys
from pathlib import Path

_here = Path(__file__).resolve()
_root_tests = _here.parents[1]
sys.path.append(str(_here.parent))

# Re-export root conftest constants and fixtures
_spec = importlib.util.spec_from_file_location("_root_conftest", _root_tests / "conftest.py")
_root_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_root_mod)

for _k, _v in _root_mod.__dict__.items():
    if not _k.startswith("_"):
        globals()[_k] = _v

from _hc import built, evidence, experiments  # noqa: E402,F401

