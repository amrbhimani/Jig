#!/bin/bash
# setup.sh ARM CASE RUN   (ARM is fusion or jig; CASE is fence, pulleys or bracket)
# Makes bench/baseline/runs/ARM/CASE-rRUN with brief.md, checks.py, TASK.md and, for the Jig arm,
# SKILL.md; for the Fusion arm a jig-team.json for the sandbox (names read from jig-local.json; the
# runs folder is ignored by git because of that).
set -e
A=$1; C=$2; R=$3
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
W="$HERE/runs/$A/$C-r$R"
rm -rf "$W"; mkdir -p "$W"
cp "$HERE/cases/$C/brief.md" "$HERE/cases/$C/checks.py" "$W/"
if [ "$A" = jig ]; then
  cp "$REPO/plugin/skills/jig-part-format/SKILL.md" "$W/SKILL.md"
  sed -e "s|@W@|$W|g" -e "s|@JIG@|$REPO/engine/.venv/bin/jig|g" "$HERE/TASK-jig.md" > "$W/TASK.md"
else
  LOCAL="$(cd "$REPO/../../.." && pwd)/jig-local.json"
  python3 - "$LOCAL" "$W/jig-team.json" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))["fusion"]
team = {"jig_team_version": 1, "team": "Jig baseline (sandbox)",
        "fusion": {"project": cfg["sandbox_project"], "work_folder": "parts", "work_subfolders": [],
                   "robot_copy": "", "robot_originals": ["test-robot"], "never_edit": ["test-robot", "export-checks"]},
        "printer": {"name": "Bambu Lab X1 Carbon", "bed_mm": [256, 256, 256], "nozzle_mm": 0.4},
        "materials": {"default": "PETG", "available": ["PETG", "PLA", "TPU 95A"]},
        "fits_mm": {"source": "not tested"}, "lessons_log": "", "robot_notes": []}
json.dump(team, open(sys.argv[2], "w"), indent=2)
PY
  sed -e "s|@W@|$W|g" -e "s|@REPO@|$REPO|g" -e "s|@LOCAL@|$LOCAL|g" "$HERE/TASK-fusion.md" > "$W/TASK.md"
fi
echo "$W"
