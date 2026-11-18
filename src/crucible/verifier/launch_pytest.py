"""UNTRUSTED-side pytest launcher (regression layer). Appends the candidate tree's import
roots to sys.path instead of prepending them, then runs pytest with the judge's args.
argv: <work> [--crucible-roots=a,b] <pytest args...>"""
import os
import sys

work, rest = sys.argv[1], sys.argv[2:]
roots = ["."]
if rest and rest[0].startswith("--crucible-roots="):
    roots, rest = rest[0].split("=", 1)[1].split(","), rest[1:]
for root in roots:
    sys.path.append(os.path.normpath(os.path.join(work, root)))
import pytest  # noqa: E402

sys.exit(pytest.main(rest))
