"""UNTRUSTED-side pytest launcher (regression layer). Appends the candidate tree
to sys.path instead of prepending it, then runs pytest with the judge's args."""
import sys

sys.path.append(sys.argv[1])
import pytest  # noqa: E402

sys.exit(pytest.main(sys.argv[2:]))
