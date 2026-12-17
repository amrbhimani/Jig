#!/bin/bash
# setup.sh GROUP PART RUN [OUT]  (GROUP is jig or b123d; PART is e.g. 04-motor-bracket)
# Makes OUT/GROUP/PART-rRUN with brief.md, TASK.md, build.sh (and SKILL.md with its references/ for jig).
# build.sh copies every attempt into attempts/NN.* and logs its JSON output next to it.
set -e
G=$1; P=$2; R=$3
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
OUT="${4:-$HERE/../runs}"
W="$OUT/$G/$P-r$R"
rm -rf "$W"; mkdir -p "$W/attempts"; W="$(cd "$W" && pwd)"
cp "$REPO/bench/format-trial/parts/$P.md" "$W/brief.md"
if [ "$G" = jig ]; then
  cp "$REPO/plugin/skills/jig-part-format/SKILL.md" "$W/SKILL.md"
  if [ -d "$REPO/plugin/skills/jig-part-format/references" ]; then
    cp -R "$REPO/plugin/skills/jig-part-format/references" "$W/references"
  fi
  sed "s|@JIG@|$REPO/engine/.venv/bin/jig|" "$HERE/build-jig.sh" > "$W/build.sh"
else
  sed -e "s|@PY@|$REPO/engine/.venv/bin/python|" -e "s|@RUNNER@|$HERE/b123d_runner.py|" "$HERE/build-b123d.sh" > "$W/build.sh"
fi
sed "s|@W@|$W|" "$HERE/TASK-$G.md" > "$W/TASK.md"
chmod +x "$W/build.sh"
echo "$W"
