#!/bin/sh
# Make one empty working folder per G4 run, with the case's input files placed.
#   sh setup.sh <scratch-dir> <runs-per-arm> <case> ...
set -e
OUT=$1; N=$2; shift 2
HERE=$(cd "$(dirname "$0")" && pwd); CASES="$HERE/../ftc/cases"
for c in "$@"; do for arm in jig plain; do i=1; while [ $i -le $N ]; do
  d="$OUT/$c/$arm-$i"; rm -rf "$d"; mkdir -p "$d"
  if [ -f "$CASES/$c/place-files.sh" ]; then (cd "$d" && bash "$CASES/$c/place-files.sh"); fi
  i=$((i+1)); done; done; done
