#!/bin/sh
# Copy one rehearsal run's record into runs/<run>/: agent transcripts (text only) and the run
# folder's JSON and Markdown (no geometry, no snapshot), with local paths replaced.
#   sh collect.sh <run> <scratch-run-dir> <tasks-dir> <name>=<agent-id> ...
set -e
RUN=$1; SRC=$2; TASKS=$3; shift 3
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../.." && pwd)
OUT="$HERE/runs/$RUN"; mkdir -p "$OUT/transcripts" "$OUT/brief"
clean() { sed -e "s#$REPO#<repo>#g" -e "s#$SRC#<run>#g" -e "s#/private/tmp/claude-[0-9]*/s/[0-9]*/scratchpad#<scratch>#g" -e "s#/private/tmp/claude-[0-9]*/[^ \"']*#<tmp>#g" -e "s#/Users/[A-Za-z0-9._-]*#<home>#g" -e "s#/\.claude/projects/[^ \"']*#/.claude/projects/<project>#g"; }
for pair in "$@"; do
  n=${pair%%=*}; id=${pair#*=}
  python3 "$HERE/usage.py" "$TASKS/$id.output" --text "$OUT/transcripts/$n.tmp" > "$OUT/transcripts/$n.usage.json"
  clean < "$OUT/transcripts/$n.tmp" > "$OUT/transcripts/$n.md"; rm "$OUT/transcripts/$n.tmp"
done
B=$(ls -d "$SRC"/team/jig/briefs/*/ | head -1)
( cd "$B" && find . \( -name '*.json' -o -name '*.md' -o -name '*.yaml' \) -not -path './run/built/*' ) | while read f; do
  mkdir -p "$OUT/brief/$(dirname "$f")"; clean < "$B/$f" > "$OUT/brief/$f"; done
clean < "$SRC/team/jig-lessons.md" > "$OUT/jig-lessons.after.md"
