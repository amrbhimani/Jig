"""Tier 3 check: new parts on the Jig test robot, scored the same way whichever arm made them.

    python check.py CASE_DIR --robot SNAPSHOT --new NEW_PARTS.json [--out result.json]

Run it with the engine's Python (``engine/.venv/bin/python``, or ``uv run --project engine python``).

NEW_PARTS.json lists the parts the run added, whichever way they were made (``new_parts.py``
writes it from a Jig brief and part files, or from a re-import of the Fusion robot copy):

    [{"name": ..., "step": "path.step", "placement": [16 floats, part frame -> robot frame, mm],
      "attach_to": "existing occurrence id or null"}, ...]

CASE_DIR/case.json names the checks and the expected result. Checks find the parts they need by
name patterns and positions, never by exact ids, so a Fusion re-import scores like a Jig run:

- holes_on_pattern: at least N round holes of the new parts (diameter in range) are coaxial with
  holes of the mount whose diameter is in the mount range (mount_d_min_mm..mount_d_max_mm), so a
  screw over a large clearance hole does not count. The mount is found by name pattern and side.
- bed_fit: each new part fits the bed in some axis-aligned orientation of its own frame.
- reach: a new part reaches at least min_mm from a joint's axis (it does its job), or at most max_mm.
- height: the top of the new parts is at least min_z_mm (robot frame, saved pose).
- interference_and_clearance: jig.audit on the robot with the new parts added (hidden parts
  included): no clash in the saved pose, and through every joint that moves the new parts or brings
  parts near them (alone and two at a time) nothing comes closer than floor_mm.

Prints PASS or FAIL per check and OVERALL, and whether that is the case's expected result.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import numpy as np


def _mat(p) -> np.ndarray:
    return np.asarray(p, dtype=float).reshape(4, 4)


def _xf(M, p):
    return (M @ np.array([*p, 1.0]))[:3]


def _xd(M, d):
    v = M[:3, :3] @ np.asarray(d, float)
    return v / np.linalg.norm(v)


def load_new(path) -> list[dict]:
    items = json.loads(Path(path).read_text())
    base = Path(path).parent
    out = []
    for i, it in enumerate(items):
        from jig.measure import load_shape

        step = Path(it["step"])
        shape = load_shape(step if step.is_absolute() else base / step)
        out.append({**it, "id": f"new-{i + 1}", "shape": shape, "M": _mat(it["placement"])})
    return out


def _round_holes(shape) -> list[dict]:
    from jig.pipeline.style import round_holes

    return round_holes(shape)


def _coaxial(a, b, tol_mm, tol_deg=1.0) -> bool:
    ang = math.degrees(math.acos(min(1.0, abs(float(np.dot(a["axis"], b["axis"]))))))
    if ang > tol_deg:
        return False
    d = np.asarray(b["center_mm"]) - np.asarray(a["center_mm"])
    off = np.linalg.norm(d - np.dot(d, a["axis"]) * np.asarray(a["axis"]))
    return off <= tol_mm


def _fits_mount(m, c) -> bool:
    """The mount's hole is one the screw is fastened through: its diameter is in the mount range
    (a 4 mm pattern hole, not a 14 mm clearance hole on the same axis)."""
    d = m.get("diameter_mm")
    lo, hi = c.get("mount_d_min_mm", 0.0), c.get("mount_d_max_mm", float("inf"))
    return d is not None and lo <= d <= hi


def check_holes_on_pattern(c, snap, new) -> tuple[bool, str]:
    from build123d import Shape

    pat = re.compile(c["mount_regex"])
    mounts = []
    ids, lo, hi = snap.world_boxes()
    for oid, a, b in zip(ids, lo, hi):
        if not pat.search(oid):
            continue
        if "side" in c:
            ax, sign = c["side"]["axis"], c["side"]["sign"]
            if sign * (a[ax] + b[ax]) / 2 <= 0:
                continue
        mounts.append(oid)
    if not mounts:
        return False, f"no occurrence matches {c['mount_regex']!r} on that side"
    mh = []
    for oid in mounts:
        M = np.asarray(snap.placement(oid), float).reshape(4, 4)
        comp = snap.occurrences[oid].component
        for h in _round_holes(Shape.cast(snap.local_shape(comp))):
            mh.append({**h, "center_mm": _xf(M, h["center_mm"]), "axis": _xd(M, h["axis"]), "occ": oid})
    hits = []
    for p in new:
        for h in _round_holes(p["shape"]):
            d = h.get("diameter_mm")
            if d is None or not (c["d_min_mm"] <= d <= c["d_max_mm"]):
                continue
            w = {**h, "center_mm": _xf(p["M"], h["center_mm"]), "axis": _xd(p["M"], h["axis"])}
            m = next((m for m in mh if _coaxial(w, m, c.get("tol_mm", 0.2)) and _fits_mount(m, c)), None)
            if m is not None:
                hits.append((p["name"], [round(float(x), 2) for x in w["center_mm"]], m["occ"]))
    ok = len(hits) >= c["min_holes"]
    return ok, f"{len(hits)} holes on the mount's pattern (need {c['min_holes']}): {hits[:6]}"


def check_bed_fit(c, snap, new) -> tuple[bool, str]:
    bed = sorted(c["bed_mm"])
    rows = []
    ok = True
    for p in new:
        bb = p["shape"].bounding_box()
        ext = sorted([bb.size.X, bb.size.Y, bb.size.Z])
        fit = all(e <= b for e, b in zip(ext, bed))
        ok &= fit
        rows.append(f"{p['name']} {ext[0]:.1f} x {ext[1]:.1f} x {ext[2]:.1f}")
    return ok, "; ".join(rows)


def _world_points(p) -> np.ndarray:
    verts, _ = p["shape"].tessellate(0.05, 0.1)
    v = np.array([[q.X, q.Y, q.Z] for q in verts], float)
    return (p["M"][:3, :3] @ v.T).T + p["M"][:3, 3]


def check_reach(c, snap, new) -> tuple[bool, str]:
    j = snap.joints[c["joint"]]
    d = j.dofs[0]
    o, a = np.asarray(d.origin_mm, float), np.asarray(d.axis, float)
    a = a / np.linalg.norm(a)
    best = 0.0
    for p in new:
        pts = _world_points(p)
        r = pts - o
        r = r - np.outer(r @ a, a)
        best = max(best, float(np.linalg.norm(r, axis=1).max()))
    ok = best >= c.get("min_mm", -1e9) and best <= c.get("max_mm", 1e9)
    return ok, f"farthest point {best:.2f} mm from the {c['joint']} axis (limits {c.get('min_mm', '-')} to {c.get('max_mm', '-')})"


def check_height(c, snap, new) -> tuple[bool, str]:
    top = max(float(_world_points(p)[:, 2].max()) for p in new)
    return top >= c["min_z_mm"], f"top of the new parts at z {top:.2f} (need {c['min_z_mm']})"


def check_interference_and_clearance(c, snap, new) -> tuple[bool, str]:
    from jig.pipeline.audit_adapter import run_audit
    from jig.snapshot.overlay import NewPart, Overlay

    ov = Overlay(snap, [NewPart(p["id"], p["name"], p["shape"], p["M"].reshape(-1).tolist(), attach_to=p.get("attach_to"))
                        for p in new])
    focus = [ov.new_occurrences[p["id"]] for p in new]
    floor = c["floor_mm"]
    rep = run_audit(ov, focus=focus, poses=[{}], floor_mm=floor)
    bad = []
    for f in rep["findings"]:
        nums = f.get("numbers", {})
        clr = nums.get("clearance_mm")
        if (f.get("severity") == "blocker" or (clr is not None and clr < floor) or "overlap_depth_mm" in nums
                or "overlap_volume_mm3" in nums):
            bad.append(f)
    closest = rep["closest"]
    # the audit measures clearance between parts that move relative to each other; parts that do
    # not move apart from the new ones need their own static clearance. Excepted: the mount, and
    # when the mount moves, the rest of the assembly that moves with it (exactly the same joints);
    # a clash with those is still a clash (the audit's saved-pose interference check).
    movers = {}
    for jn, j in ov.joints.items():
        if j.dofs:
            for o in ov.moved_by(jn):
                movers.setdefault(o, set()).add(jn)
    static = []
    for p in new:
        mount = p.get("attach_to")
        group = movers.get(mount, set()) if mount else set()
        occ = ov.new_occurrences[p["id"]]
        shp = ov.shape(occ)
        bb = shp.bounding_box()
        lo, hi = [bb.min.X, bb.min.Y, bb.min.Z], [bb.max.X, bb.max.Y, bb.max.Z]
        for other in ov.near_box(lo, hi, floor):
            if other in focus or other == mount or ov.components[ov.occurrences[other].component].geometry is None:
                continue
            if group and movers.get(other, set()) == group:
                continue  # the moving assembly the part is fixed to (shaft, hub): only clashes count there
            d = shp.distance_to(ov.shape(other))
            static.append((d, ov.occurrences[other].name, p["name"]))
    static.sort()
    if static and static[0][0] < floor:
        d, other, mine = static[0]
        return False, f"{mine} is {d:.2f} mm from {other} in the saved pose (need {floor})"
    if bad:
        return False, f"{len(bad)} findings: " + " | ".join(f.get("summary", "") for f in bad)
    if closest is not None and closest["clearance_mm"] < floor:
        return False, f"closest {closest['clearance_mm']:.2f} mm ({closest.get('parts')}) at {closest.get('pose')}"
    near = "none within the search distance" if closest is None else (
        f"closest {closest['clearance_mm']:.2f} mm, {' and '.join(ov.occurrences[x].name for x in closest['parts'])}")
    st = f"static: {static[0][0]:.2f} mm to {static[0][1]}" if static else f"static: nothing within {floor} mm but the mount"
    return True, f"no clash; moving: {near}; {st}; joints swept: {rep['focus_joints']}"


CHECKS = {
    "holes_on_pattern": check_holes_on_pattern,
    "bed_fit": check_bed_fit,
    "reach": check_reach,
    "height": check_height,
    "interference_and_clearance": check_interference_and_clearance,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("case")
    ap.add_argument("--robot", required=True, help="the fixture robot's snapshot folder")
    ap.add_argument("--new", required=True, help="new-parts.json")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    from jig.snapshot.loader import load

    case = json.loads((Path(a.case) / "case.json").read_text())
    snap = load(a.robot)
    new = load_new(a.new)
    rows = []
    want = case.get("new_parts", {})
    ok_count = want.get("min", 1) <= len(new) <= want.get("max", 99)
    rows.append({"check": "new parts", "ok": ok_count, "detail": f"{len(new)}: {[p['name'] for p in new]}"})
    if ok_count:
        for c in case["checks"]:
            ok, detail = CHECKS[c["kind"]](c, snap, new)
            rows.append({"check": c.get("label", c["kind"]), "ok": bool(ok), "detail": detail})
    overall = all(r["ok"] for r in rows)
    for r in rows:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + ": " + r["detail"])
    expected = case["expected"]["overall"]
    got = "PASS" if overall else "FAIL"
    print(f"OVERALL {got} (expected {expected}{': ' + case['expected']['why'] if case['expected'].get('why') else ''})")
    if a.out:
        Path(a.out).write_text(json.dumps({"case": case["id"], "overall": got, "expected": expected, "checks": rows}, indent=1))
    return 0 if got == expected else 1


if __name__ == "__main__":
    sys.exit(main())
