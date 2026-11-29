#!/usr/bin/env bash
# Clone the showcase target repositories at pinned commits and give each its own venv.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT=${1:-targets}
mkdir -p "$ROOT"; cd "$ROOT"
clone () { # name url sha install-spec
  [ -d "$1" ] || git clone -q "$2" "$1"
  git -C "$1" checkout -q "$3"
  printf '.rmvenv/\n*.egg-info/\n__pycache__/\n.coverage\n' >> "$1/.git/info/exclude"
  (cd "$1" && uv venv -q .rmvenv -p 3.12 && VIRTUAL_ENV=.rmvenv uv pip install -q -e "$4" pytest pytest-cov freezegun)
}
clone cachetools     https://github.com/tkem/cachetools.git              321a3b6bbece97b4b40ac92e72267067aad474d3 .
clone toolz          https://github.com/pytoolz/toolz.git                451af60dec590a6010e2babdbf391ea8f815122f .
clone itsdangerous   https://github.com/pallets/itsdangerous.git         672971d66a2ef9f85151e53283113f33d642dabd .
clone python-slugify https://github.com/un33k/python-slugify.git         061663bad46b2b2f765a7f46c9a3fb8e3bddf288 .
clone humanize       https://github.com/python-humanize/humanize.git     74f1c4ab64388a8e3449b7004f2b4c9b30f61e6d ".[tests]"
if [ ! -d tinyshop ]; then
  python3 "$HERE/examples/make_tinyshop.py" tinyshop
  printf '.rmvenv/\n*.egg-info/\n__pycache__/\n.coverage\n' >> tinyshop/.git/info/exclude
  (cd tinyshop && uv venv -q .rmvenv -p 3.12 && VIRTUAL_ENV=.rmvenv uv pip install -q -e . pytest pytest-cov)
fi
echo "targets ready in $ROOT"
