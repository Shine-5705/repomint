#!/usr/bin/env bash
# Mint the showcase task set across all configured targets, then self-check every task.
set -euo pipefail
ROOT=${ROOT:-/workspace/repomint-work/targets}
OUT=${OUT:-/workspace/repomint-work/out_v1}
CFGS="configs/tinyshop.yaml configs/cachetools.yaml configs/toolz.yaml configs/itsdangerous.yaml configs/slugify.yaml configs/humanize.yaml"
python3 -u -m repomint --root "$ROOT" mint $CFGS --out "$OUT" --seed 7
python3 -u -m repomint --root "$ROOT" selfcheck $CFGS --out "$OUT"
