#!/bin/sh
# Harbor verifier entry point. All decisions are made by the trusted judge (root).
set -u
mkdir -p /logs/verifier
exec /usr/local/bin/python3 -I /tests/crucible/judge.py \
  --tests /tests --patch-dir /crucible_out --out /logs/verifier
