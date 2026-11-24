"""pytest plugin: one final outcome per node id, written as JSON to $CRUCIBLE_OUTCOMES.

A test counts as "passed" only if setup, call and teardown all passed. Any failed phase gives
"failed"; a skip (including xfail) gives "skipped". Collection errors are recorded per file.
"""
import json
import os

_OUT = {}


def pytest_runtest_logreport(report):
    prev = _OUT.get(report.nodeid)
    if report.failed:
        _OUT[report.nodeid] = "failed"
    elif report.skipped and prev != "failed":
        _OUT[report.nodeid] = "skipped"
    elif report.passed and report.when == "call" and prev is None:
        _OUT[report.nodeid] = "passed"


def pytest_collectreport(report):
    if report.failed:
        _OUT[report.nodeid or "<collection>"] = "collection_error"


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("CRUCIBLE_OUTCOMES")
    if path:
        with open(path, "w") as f:
            json.dump({"exitstatus": int(exitstatus), "outcomes": _OUT}, f, indent=0, sort_keys=True)
