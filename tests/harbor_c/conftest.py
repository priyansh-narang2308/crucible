"""Registers the shared Phase C fixtures defined in _hc.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _hc import built, evidence, experiments  # noqa: E402,F401
