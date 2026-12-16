"""Print the skill listing a session with the jig plugin installed would show: name and description of every plugin skill."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
for f in sorted(root.glob("skills/*/SKILL.md")):
    head = f.read_text(encoding="utf-8").split("---")[1]
    name = re.search(r"^name:\s*(.+)$", head, re.M).group(1).strip()
    desc = re.search(r"^description:\s*(.+)$", head, re.M).group(1).strip().strip('"')
    print(f"- jig:{name}: {desc}  (file: {f})")
