"""Collect the G4 runs: per run, usage (tokens, time), the scrubbed transcript, the final answer, and the paths it opened.

    python collect.py <ids.txt> <tasks-dir> <scratch-g4-dir> <out-dir>

ids.txt lines: <case> <arm-run> <agent-id>. Writes <out>/<case>/<arm-run>.{md,usage.json,answer.md} and <out>/paths.json.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
ids, tasks, scratch, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])


def clean(s):
    s = s.replace(str(REPO), "<repo>").replace(str(scratch), "<g4>")
    s = re.sub(r"/private/tmp/claude-\d+/s/\d+/scratchpad", "<scratch>", s)
    s = re.sub(r"/\.claude/projects/[^\s\"']*", "/.claude/projects/<project>", s)
    return re.sub(r"/Users/[A-Za-z0-9._-]+", "<home>", s)


paths = {}
for line in open(ids):
    if not line.strip():
        continue
    case, run, aid = line.split()
    src = tasks / f"{aid}.output"
    d = out / case
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"{run}.tmp"
    u = subprocess.run([sys.executable, str(HERE.parent / "rehearsal" / "usage.py"), str(src), "--text", str(tmp)],
                       capture_output=True, text=True, check=True).stdout
    (d / f"{run}.usage.json").write_text(u)
    (d / f"{run}.md").write_text(clean(tmp.read_text()))
    tmp.unlink()
    rows = [json.loads(x) for x in open(src) if x.strip()]
    texts, opened, writes = [], [], []
    for e in rows:
        if e.get("type") != "assistant":
            continue
        for b in (e.get("message") or {}).get("content") or []:
            if b.get("type") == "text" and b["text"].strip():
                texts.append(b["text"])
            if b.get("type") == "tool_use":
                i = b.get("input") or {}
                if b.get("name") == "SubagentHandback":
                    texts.append(i.get("message", ""))
                    continue
                p = i.get("file_path") or i.get("command") or i.get("pattern") or ""
                opened.append(clean(str(p))[:160])
                if b.get("name") in ("Write", "Edit"):
                    writes.append(clean(str(p)))
    (d / f"{run}.answer.md").write_text(clean(texts[-1] if texts else ""))
    paths[f"{case}/{run}"] = {"tools": opened, "writes": writes}
(out / "paths.json").write_text(json.dumps(paths, indent=1))
