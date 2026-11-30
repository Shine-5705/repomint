#!/bin/bash
# Verifier: runs the existing regression suite and the hidden feature tests, then writes the reward.
# Outcomes are recorded per exact pytest node id by /tests/results_plugin.py (no output parsing).
mkdir -p /logs/verifier
export PYTHONPATH=/tests PYTHONDONTWRITEBYTECODE=1
cd /app
REPOMINT_RESULTS=/logs/verifier/regression.json python -m pytest -q -p no:cacheprovider -p results_plugin \
  --continue-on-collection-errors -o addopts= -m "not stress" tests > /logs/verifier/regression.log 2>&1
cd /tests
REPOMINT_RESULTS=/logs/verifier/feature.json python -m pytest -q -p no:cacheprovider -p results_plugin \
  -o addopts= --rootdir=/tests test_feature.py > /logs/verifier/feature.log 2>&1
python /tests/grade.py /logs/verifier/feature.json /logs/verifier/regression.json /tests/fail_to_pass.json \
  /tests/pass_to_pass.json > /logs/verifier/reward.txt 2> /logs/verifier/grade.log
cat /logs/verifier/reward.txt /logs/verifier/grade.log
