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
  rm -rf "$FIX"; "$JIG" testrobot make "$FIX" --revision 2 > /dev/null  # revision 2: the cases name its parts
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
  # The arm may change only the robot copy and new documents in test-robot/tier3-parts. The skill's
  # guard needs the copy inside its work folder, so the work folder is test-robot, with every other
  # document known to be there on the never-edit list. Before a run, list test-robot read-only and
  # add any document not named here (TEST_ROBOT_DOCS, comma-separated).
  python3 - "$LOCAL" "$W/jig-team.json" "$COPY" "${TEST_ROBOT_DOCS:-}" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))["fusion"]
copy, extra = sys.argv[3], [d for d in sys.argv[4].split(",") if d.strip()]
known = ["jig-test-robot", "Turret", "jig-test-robot (rev 1)", "Turret (rev 1)", "jig-test-robot - Jig copy"] + extra
team = {"jig_team_version": 1, "team": "Jig tier 3 (sandbox)",
        "fusion": {"project": cfg["sandbox_project"], "work_folder": "test-robot", "work_subfolders": ["tier3-parts"],
                   "robot_copy": "test-robot/" + copy,
                   "robot_originals": ["test-robot/jig-test-robot", "test-robot/Turret"],
                   "never_edit": ["test-robot/" + d for d in known if d != copy] + ["parts", "export-checks"]},
        "printer": {"name": "Bambu Lab X1 Carbon", "bed_mm": [256, 256, 256], "nozzle_mm": 0.4},
        "materials": {"default": "PETG", "available": ["PETG", "PLA", "TPU 95A"]},
        "fits_mm": {"source": "not tested"}, "lessons_log": "", "robot_notes": []}
json.dump(team, open(sys.argv[2], "w"), indent=2)
PY
  sed -e "s|@W@|$W|g" -e "s|@REPO@|$REPO|g" -e "s|@LOCAL@|$LOCAL|g" -e "s|@COPY@|$COPY|g" "$HERE/TASK-fusion.md" > "$W/TASK.md"
fi
echo "$W"
