#!/bin/bash
# Tier-1 script evals: no LLM, no network. PYTHON overrides the interpreter.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(cd "$HERE/.." && pwd)"
# sibling workspace venv: climb upward — repo layout may shift the depth
VENV=""
d="$SKILL"
for _ in 1 2 3 4; do
  [ -x "$d/pdf-to-excel-workspace/.venv/bin/python" ] && VENV="$d/pdf-to-excel-workspace/.venv/bin/python" && break
  d="$(dirname "$d")"
done
export PYTHON="${PYTHON:-$( [ -x "$VENV" ] && echo "$VENV" || echo python3 )}"
echo "using interpreter: $PYTHON"
# keep bytecode out of the skill folder — it would bloat the M365 upload zip
export PYTHONDONTWRITEBYTECODE=1
exec "$PYTHON" -B -m unittest discover -s "$HERE" -p "test_*.py" -v
