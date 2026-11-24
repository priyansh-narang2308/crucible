#!/bin/bash
# Verifier: restore the base test tree, add the hidden feature tests, grade.
set -uo pipefail
mkdir -p /logs/verifier
cd /app || exit 3
rm -rf tests pyproject.toml
# untracked pytest configuration the agent may have added is removed too
rm -f conftest.py pytest.ini tox.ini setup.cfg .pytest.ini
tar -xzf /tests/pristine_tests.tar.gz -C /app || exit 3
cp -R /tests/feature/. /app/ || exit 3
exec python /tests/grade.py
