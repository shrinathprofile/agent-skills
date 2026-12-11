#!/bin/bash
# Tier-1 script evals: no LLM, no network. PYTHON overrides the interpreter.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(cd "$HERE/.." && pwd)"
# sibling workspace venv: climb upward, any *-workspace
VENV=""
d="$SKILL"
for _ in 1 2 3 4 5; do
  for c in "$d"/*-workspace/.venv/bin/python; do
    [ -x "$c" ] && VENV="$c" && break 2
  done
  d="$(dirname "$d")"
done
export PYTHON="${PYTHON:-$( [ -n "$VENV" ] && echo "$VENV" || echo python3 )}"
echo "using interpreter: $PYTHON"
# keep bytecode out of the skill folder — it would bloat the M365 upload zip
export PYTHONDONTWRITEBYTECODE=1
exec "$PYTHON" -B -m unittest discover -s "$HERE" -p "test_*.py" -v
