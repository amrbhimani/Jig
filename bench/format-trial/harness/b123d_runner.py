"""Run a build123d script that leaves its result in a variable named `part`; print volume and box."""
import json, runpy, sys, traceback
try:
    ns = runpy.run_path(sys.argv[1], run_name="__main__")
except BaseException as err:
    tb = traceback.format_exc().strip().splitlines()
    print(json.dumps({"ok": False, "error": f"{type(err).__name__}: {err}", "traceback_tail": tb[-6:]}))
    sys.exit(1)
part = ns.get("part")
if part is None:
    print(json.dumps({"ok": False, "error": "the script must leave the finished shape in a variable named `part`"}))
    sys.exit(1)
try:
    solids = part.solids()
    bb = part.bounding_box(optimal=True)
    print(json.dumps({"ok": True, "volume_mm3": round(part.volume, 4), "solids": len(solids),
                      "bbox_mm": [round(v, 4) for v in (bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z)]}))
except Exception as err:
    print(json.dumps({"ok": False, "error": f"{type(err).__name__}: {err}"}))
    sys.exit(1)
