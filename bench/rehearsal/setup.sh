#!/bin/sh
# Make a fresh rehearsal team folder: the test robot with its planted faults, the team config,
# the lessons log. The ground truth goes OUTSIDE the team folder: the planner must not see it.
# usage: setup.sh <run dir> [jig command]
set -eu
RUN="$1"; JIG="${2:-jig}"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$RUN/team/robots" "$RUN/hidden"
"$JIG" testrobot make "$RUN/team/robots/test-robot"
mv "$RUN/team/robots/test-robot/ground-truth.json" "$RUN/team/robots/test-robot/robot-definition.json" "$RUN/hidden/"
cp "$HERE/team/jig-team.json" "$HERE/team/jig-lessons.md" "$RUN/team/"
mkdir -p "$RUN/team/jig/briefs"
echo "team folder: $RUN/team"
