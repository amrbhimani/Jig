#!/bin/bash
# setup.sh ARM CASE RUN   (ARM is jig or fusion; CASE is a folder in cases/)
# Makes runs/ARM/CASE-rRUN holding only what that arm may see: the case's brief.md, never its
# case.json or key/. The fixture robot (runs/fixture, made once by `jig testrobot make`) goes in as
# W/robot for the Jig arm; the Fusion arm works on a sandbox copy of the same robot in Fusion.
set -e
A=$1; C=$2; R=$3
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
JIG="$REPO/engine/.venv/bin/jig"
FIX="$HERE/runs/fixture"
if [ ! -f "$FIX/snapshot/manifest.json" ]; then
  rm -rf "$FIX"; "$JIG" testrobot make "$FIX" > /dev/null
fi
W="$HERE/runs/$A/$C-r$R"
rm -rf "$W"; mkdir -p "$W"
cp "$HERE/cases/$C/brief.md" "$W/"
if [ "$A" = jig ]; then
  cp -R "$FIX/snapshot" "$W/robot"
  cp "$REPO/plugin/skills/jig-part-format/SKILL.md" "$W/SKILL.md"
  cp "$REPO/docs/brief-format.md" "$W/BRIEF-FORMAT.md"
  cp "$REPO/plugin/skills/jig-stage-fit/SKILL.md" "$W/FIT.md"
  sed -e "s|@W@|$W|g" -e "s|@JIG@|$JIG|g" "$HERE/TASK-jig.md" > "$W/TASK.md"
else
  LOCAL="$(cd "$REPO/../../.." && pwd)/jig-local.json"
  COPY="${COPY:-jig-test-robot - Jig copy - $C-r$R}"
  sed -e "s|@W@|$W|g" -e "s|@REPO@|$REPO|g" -e "s|@LOCAL@|$LOCAL|g" -e "s|@COPY@|$COPY|g" "$HERE/TASK-fusion.md" > "$W/TASK.md"
  cp "$REPO/bench/baseline/runs/fusion-team.json" "$W/jig-team.json" 2>/dev/null || true
fi
echo "$W"
