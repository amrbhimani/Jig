"""Plant a defect in a built part, as a builder slip the part stage has already passed.

Used once per planted run, after stage 1 passes and before the checkers start:
    python plant.py <brief.json> [--mm 12] [--feature NAME]
Picks the first part with a placement (preferring one attached to a moving occurrence) and adds
--mm to the distance of its longest extrude (or of the extrude named --feature), then prints what
it changed. The brief is not
touched (it stays frozen); only the part file changes, as a careless rebuild would.
"""
import argparse, json, re, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("brief")
ap.add_argument("--mm", type=float, default=12.0)
ap.add_argument("--feature", help="extrude name to change instead of the longest")
a = ap.parse_args()
brief_path = Path(a.brief)
b = json.loads(brief_path.read_text())
placed = [p for p in b["parts"] if p.get("placement")]
placed.sort(key=lambda p: not p["placement"].get("attach_to"))
if not placed:
    sys.exit("no placed part to plant a defect in")
part = placed[0]
f = brief_path.parent / "parts" / (part.get("file") or f"{part['id']}.yaml")
text = f.read_text()
lines = text.splitlines()
best = None  # (value, line index) of the largest numeric extrude distance or its param
params = {}
for ln in lines:
    m = re.match(r"\s*-\s*\{\s*name:\s*([A-Za-z_]\w*)\s*,\s*value:\s*([-\d.]+)", ln)
    if m:
        params[m.group(1)] = float(m.group(2))
in_extrude = False
for i, ln in enumerate(lines):
    m0 = re.match(r"\s*-\s*extrude\s*:\s*(.*?)\s*$", ln)
    if m0:
        in_extrude = a.feature is None or m0.group(1) == a.feature
        continue
    if re.match(r"\s*-\s*\w+\s*:", ln):
        in_extrude = False
    m = re.match(r"(\s*distance:\s*)(.+?)\s*$", ln)
    if in_extrude and m:
        expr = m.group(2)
        val = params.get(expr.strip()) if expr.strip() in params else None
        try:
            val = float(expr) if val is None else val
        except ValueError:
            val = val
        if a.feature and in_extrude:
            best = (val, i, m.group(1), expr)
            in_extrude = False
        elif val is not None and (best is None or val > best[0]):
            best = (val, i, m.group(1), expr)
if best is None:
    sys.exit(f"no extrude with a readable distance in {f}")
val, i, head, expr = best
lines[i] = f"{head}({expr}) + {a.mm:g}"
f.write_text("\n".join(lines) + ("\n" if text.endswith("\n") else ""))
print(json.dumps({"planted": True, "part": part["id"], "file": str(f), "line": i + 1,
                  "was": expr, "now": f"({expr}) + {a.mm:g}", "added_mm": a.mm}))
