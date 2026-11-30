#!/usr/bin/env bash
# Clone pallets/click at the verified baseline and create the venv the factory uses.
#   scripts/setup_click.sh [dest] [ref]
set -euo pipefail
DEST=${1:-work/click}
REF=${2:-8.5.1}
EXPECT=cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
PY=${PYTHON:-python3.12}
if [ ! -d "$DEST/.git" ]; then
  git clone --quiet https://github.com/pallets/click.git "$DEST"
fi
git -C "$DEST" checkout --quiet --detach "$REF"
HEAD=$(git -C "$DEST" rev-parse HEAD)
if [ "$REF" = "8.5.1" ] && [ "$HEAD" != "$EXPECT" ]; then
  echo "unexpected commit $HEAD for $REF" >&2; exit 1
fi
command -v "$PY" >/dev/null || PY=python3
"$PY" -m venv "$DEST/.rmvenv"
"$DEST/.rmvenv/bin/pip" install --quiet -e "$DEST" "pytest==9.2.0"
echo "click $REF at $HEAD ready: $DEST (venv $DEST/.rmvenv)"
