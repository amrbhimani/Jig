"""Build blind judge packets: answers shuffled to R1..Rn, "Jig" replaced by "the engine", any "Notes for the caller" section cut.

    python packet.py <runs-dir> <out-dir> <seed> <case>:<run>,<run>,... [...]

Writes <out>/<case>.md and <out>/key.json.
"""
import json
import random
import re
import sys
from pathlib import Path

runs, out, seed = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
rng = random.Random(seed)
key = {}
for spec in sys.argv[4:]:
    case, names = spec.split(":")
    names = names.split(",")
    rng.shuffle(names)
    key[case] = {}
    parts = []
    for i, n in enumerate(names, 1):
        a = (runs / case / f"{n}.answer.md").read_text()
        a = re.split(r"\n#+\s*Notes for the caller.*", a, flags=re.I | re.S)[0]
        a = re.sub(r"\bJig\b", "the engine", a)
        a = re.sub(r"\bjig\b", "engine", a)
        parts.append(f"=== ANSWER R{i} ===\n{a.strip()}\n")
        key[case][f"R{i}"] = n
    (out / f"{case}.md").write_text("\n".join(parts))
(out / "key.json").write_text(json.dumps(key, indent=1))
