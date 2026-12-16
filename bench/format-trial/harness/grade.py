"""Grade every logged attempt against the answer key. Usage: grade.py TRIAL_DIR ANSWERS_JSON"""
import json, sys
from pathlib import Path

VOL_REL, BOX_MM = 1e-3, 0.01
root, key = Path(sys.argv[1]), json.load(open(sys.argv[2]))

def correct(out, k):
    if not out.get("ok"):
        return False
    if out.get("bodies", 1) != 1 and out.get("solids", 1) != 1:
        return False
    return (abs(out["volume_mm3"] - k["volume_mm3"]) / k["volume_mm3"] < VOL_REL
            and max(abs(a - b) for a, b in zip(out["bbox_mm"], k["bbox_mm"])) < BOX_MM)

rows = []
for g in ("jig", "b123d"):
    for w in sorted((root / g).glob("*-r*")):
        part, run = w.name.rsplit("-r", 1)
        outs = []
        for f in sorted((w / "attempts").glob("*.json")):
            try:
                outs.append(json.loads(f.read_text().strip().splitlines()[-1]))
            except Exception:
                outs.append({"ok": False, "error": "no output"})
        if not outs:
            continue
        k = key[part]
        first_ok = next((i + 1 for i, o in enumerate(outs) if correct(o, k)), None)
        errors = []
        for o in outs:
            if not o.get("ok"):
                e = o.get("error")
                errors.append(e.get("code") if isinstance(e, dict) else str(e).split(":")[0])
            elif not correct(o, k):
                errors.append(f"wrong part ({o['volume_mm3']:.1f} mm3)")
        rows.append({"group": g, "part": part, "run": int(run), "attempts": len(outs),
                     "built_first_try": bool(outs[0].get("ok")), "first_try_correct": first_ok == 1,
                     "attempts_to_correct": first_ok, "final_correct": correct(outs[-1], k), "errors": errors})
print(json.dumps(rows, indent=0))
