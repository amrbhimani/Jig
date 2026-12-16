#!/bin/bash
# usage: ./build.sh   (runs part.py in this folder; every attempt is kept in attempts/)
cd "$(dirname "$0")"
N=$(printf "%02d" $(( $(ls attempts | grep -c '\.py$') + 1 )))
cp part.py "attempts/$N.py" || exit 1
"@PY@" -I "@RUNNER@" part.py | tee "attempts/$N.json"
