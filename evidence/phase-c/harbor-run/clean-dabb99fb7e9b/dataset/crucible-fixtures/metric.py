# /// script
# dependencies = []
# ///
"""Probe metric: if Harbor ever loads this file on the local-dataset path it writes a sentinel
next to itself and reports a distinctive key. Used to TEST whether metric.py is loaded."""
import json
import pathlib
import sys

pathlib.Path(__file__).with_name("METRIC_PY_WAS_LOADED").write_text("yes")
print(json.dumps({"crucible_probe_metric": 42}))
