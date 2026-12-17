"""Dry run of the Fusion arm's scoring, offline, on the recorded Fusion import of the test robot.

    python dryrun_fusion.py CASE [--work DIR]

The recorded import (engine/tests/fusion/recorded/testrobot-import/scan-v2.json) stands in for a
re-import of the robot copy. The case's reference answer is added to it as a Fusion arm would leave
it: a new component, an occurrence placed in Fusion's frame, and a rigid joint to the part it
mounts on. Then the same path a real run takes: `prepare`, `new_parts.py import`, `check.py`.

The recording is of revision 1 of the robot, so new parts are found against the revision 1 native
robot; `check.py` then scores them on the revision 2 fixture as usual. Run with the engine's Python.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RECORDED = REPO / "engine/tests/fusion/recorded/testrobot-import/scan-v2.json"


def fusion_frame(native, scan) -> np.ndarray:
    """R with native = R @ fusion for every occurrence of the recording (checked to 1e-9)."""
    rs = [np.asarray(native.placement(o["id"]), float).reshape(4, 4) @ np.linalg.inv(np.asarray(o["placement_fusion_mm"]).reshape(4, 4))
          for o in scan["occurrences"] if o["id"] in native.occurrences]
    spread = max(np.abs(r - rs[0]).max() for r in rs)
    if spread > 1e-9:
        raise SystemExit(f"the recording and the native robot disagree on the frame by {spread}")
    return rs[0]


def main(argv=None) -> int:
    from build123d import export_step
    from jig.part import build
    from jig.pipeline import brief as briefs
    from jig.snapshot.loader import load
    from jig.snapshot.prepare import prepare

    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--work", default=str(HERE / "runs" / "dryrun"))
    a = ap.parse_args(argv)
    case = HERE / "cases" / a.case
    work = Path(a.work) / a.case
    r1 = Path(a.work) / "robot-r1"
    if not (r1 / "snapshot" / "manifest.json").is_file():
        from jig.testrobot.write import make_snapshot

        make_snapshot(r1, revision=1)
    shutil.rmtree(work, ignore_errors=True)
    imp = work / "import"
    (imp / "fusion").mkdir(parents=True)
    (imp / "parts").mkdir()
    native = load(r1 / "snapshot")
    scan = json.loads(RECORDED.read_text(encoding="utf-8"))
    R = fusion_frame(native, scan)
    nocc = {o.id: o.component for o in native.occurrences.values()}
    comp_id = {c["key"]: c["id"] for c in scan["components"]}
    for o in scan["occurrences"]:
        c = native.components[nocc[o["id"]]]
        if c.geometry is not None and c.geometry.step:
            shutil.copy(r1 / "snapshot" / c.geometry.step, imp / "parts" / f"{comp_id[o['component']]}.step")

    brief = briefs.load(case / "key" / "brief.json")
    added = []
    for i, p in enumerate(b for b in brief.parts if b.placement is not None):
        shape = build(case / "key" / "parts" / f"{p.id}.yaml").shape()
        key, cid = f"component-new-{i + 1}", f"new-{p.id}"
        export_step(shape, str(imp / "parts" / f"{cid}.step"))
        bb = shape.bounding_box()
        src = {"volume_mm3": shape.volume, "com_mm": list(shape.center()), "mass_g": 1.27e-3 * shape.volume,
               "area_mm2": shape.area, "bbox_min_mm": [bb.min.X, bb.min.Y, bb.min.Z],
               "bbox_max_mm": [bb.max.X, bb.max.Y, bb.max.Z], "face_count": len(shape.faces())}
        scan["components"].append({
            "key": key, "id": cid, "name": p.name, "part_number_text": None, "description": None, "document": "root",
            "linked": False, "children": 0, "mesh_bodies": 0, "fingerprint": f"dryrun-{p.id}", "source": src,
            "bodies": [{"name": "Body1", "material": "PETG", "density_g_per_cm3": 1.27, "mass_g": 1.27e-3 * shape.volume,
                        "volume_mm3": shape.volume, "area_mm2": shape.area, "com_mm": list(shape.center()),
                        "faces": len(shape.faces()), "hidden": False}]})
        N = np.asarray(p.placement.matrix, float).reshape(4, 4)
        F = np.linalg.inv(R) @ N
        occ = f"{p.name}:1"
        scan["occurrences"].append({
            "id": occ, "name": occ, "fusion_name": occ, "component": key, "parent": None,
            "placement_fusion_mm": F.reshape(-1).tolist(), "light_bulb_on": True, "visible": True,
            "grounded": False, "referenced": False, "suppressed": False})
        scan["joints"].append({
            "name": f"{p.name} to mount", "kind": "joint", "type": "rigid", "from_linked_frame": False,
            "occurrence_one": occ, "occurrence_two": p.placement.attach_to, "origin_mm": [0.0, 0.0, 0.0],
            "dofs": [], "suppressed": False, "locked": False, "healthy": True, "context": None})
        added.append({"id": p.id, "occurrence": occ, "attach_to": p.placement.attach_to, "placement": N.reshape(-1).tolist()})
    (imp / "fusion" / "scan.json").write_text(json.dumps(scan), encoding="utf-8")
    prepare(imp)

    sys.path.insert(0, str(HERE))
    import new_parts

    out = work / "new"
    out.mkdir()
    items = new_parts.from_snapshots(native, load(imp), out)
    (out / "new-parts.json").write_text(json.dumps(items, indent=1), encoding="utf-8")
    ok = len(items) == len(added)
    for want, got in zip(added, items, strict=False):
        same = np.allclose(want["placement"], got["placement"], atol=1e-6) and want["attach_to"] == got["attach_to"]
        ok &= same
        print(f"{'PASS' if same else 'FAIL'} found {got['name']} on {got['attach_to']}, placement "
              f"{'as the key' if same else 'differs from the key'}")
    print(f"{'PASS' if ok else 'FAIL'} new parts found: {len(items)} (added {len(added)})")
    r = subprocess.run([sys.executable, str(HERE / "check.py"), str(case), "--robot", str(HERE / "runs/fixture/snapshot"),
                        "--new", str(out / "new-parts.json"), "--out", str(work / "result.json")], check=False)
    return 0 if ok and r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
