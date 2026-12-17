#!/bin/bash
# score.sh ARM CASE RUN [RESULT_SNAPSHOT]
# Jig arm: the run's brief.json and part files. Fusion arm: a prepared snapshot of the re-imported
# robot copy (RESULT_SNAPSHOT). Writes W/new/new-parts.json and W/result.json; prints the check.
set -e
A=$1; C=$2; R=$3
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
PY="$REPO/engine/.venv/bin/python"
W="$HERE/runs/$A/$C-r$R"
if [ "$A" = jig ]; then
  "$PY" "$HERE/new_parts.py" jig "$W/brief.json" "$W" -o "$W/new" > /dev/null
else
  "$PY" "$HERE/new_parts.py" import "$HERE/runs/fixture/snapshot" "$4" -o "$W/new" > /dev/null
fi
"$PY" "$HERE/check.py" "$HERE/cases/$C" --robot "$HERE/runs/fixture/snapshot" --new "$W/new/new-parts.json" --out "$W/result.json"
