"""Write new-parts.json for check.py, from either arm's output.

    python new_parts.py jig BRIEF_JSON PARTS_DIR -o OUT_DIR
        Jig arm: every placed part in the brief, built from its part file in PARTS_DIR.
    python new_parts.py import ROBOT_SNAPSHOT RESULT_SNAPSHOT -o OUT_DIR
        Fusion arm: the occurrences of a re-import of the robot copy (prepared snapshot) that the
        fixture robot does not have, each with its exact shape, its placement, and the existing
        occurrence it is jointed to. An occurrence is the fixture's when its id is, or when a fixture
        occurrence has the same world box (0.01 mm) and volume (0.1 %), so renamed parts still match.

OUT_DIR gets new-parts.json and one STEP per part. Run with the engine's Python.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np


def from_jig(brief_path, parts_dir, out: Path) -> list[dict]:
    from build123d import export_step
    from jig.part import build
    from jig.pipeline import brief as briefs

    brief = briefs.load(Path(brief_path))
    items = []
    for p in brief.parts:
        if p.placement is None:
            continue
        src = Path(parts_dir) / f"{p.id}.yaml"
        if not src.is_file():
            raise SystemExit(f"no part file {src} for placed part {p.id!r}")
        step = out / f"{p.id}.step"
        export_step(build(src).shape(), str(step))
        items.append({"name": p.name, "step": step.name, "placement": [float(x) for x in p.placement.matrix],
                      "attach_to": p.placement.attach_to, "from": str(src)})
    return items


def _volume(snap, oid: str) -> float | None:
    vols = [getattr(b, "volume_mm3", None) for b in snap.components[snap.occurrences[oid].component].bodies]
    return sum(vols) if vols and all(v is not None for v in vols) else None


def _match(base, res) -> dict[str, str]:
    """Result occurrence id -> fixture occurrence id: by id, else by world box and volume."""
    out = {oid: oid for oid in res.occurrences if oid in base.occurrences}
    bids, blo, bhi = base.world_boxes()
    rids, rlo, rhi = res.world_boxes()
    taken = set(out.values())
    for oid, lo, hi in zip(rids, rlo, rhi, strict=True):
        if oid in out:
            continue
        rv = _volume(res, oid)
        for bid, l2, h2 in zip(bids, blo, bhi, strict=True):
            if bid in taken or max(np.abs(l2 - lo).max(), np.abs(h2 - hi).max()) > 0.01:
                continue
            bv = _volume(base, bid)
            if rv is not None and bv is not None and abs(rv - bv) > 1e-3 * bv:
                continue
            out[oid] = bid
            taken.add(bid)
            break
    return out


def _joint_partner(snap, oid: str, known: set[str]) -> str | None:
    """The existing occurrence a new one is jointed to (directly, or through its parents)."""
    chain = [oid]
    o = snap.occurrences[oid]
    while o.parent:
        chain.append(o.parent)
        o = snap.occurrences[o.parent]
    for j in snap.joints.values():
        a, b = j.occurrence_one, j.occurrence_two
        for mine, other in ((a, b), (b, a)):
            if mine in chain and other in known:
                return other
    return None


def from_import(robot_dir, result_dir, out: Path) -> list[dict]:
    from jig.snapshot.loader import load

    return from_snapshots(load(robot_dir), load(result_dir), out)


def from_snapshots(base, res, out: Path) -> list[dict]:
    from build123d import Shape, export_step

    match = _match(base, res)
    known = set(match)
    new = [oid for oid, o in res.occurrences.items() if oid not in known and res.components[o.component].geometry is not None]
    items = []
    for i, oid in enumerate(sorted(new)):
        comp = res.occurrences[oid].component
        shape = Shape.cast(res.local_shape(comp))
        step = out / f"new-{i + 1}.step"
        export_step(shape, str(step))
        M = np.asarray(res.placement(oid), float).reshape(-1)
        items.append({"name": res.occurrences[oid].name, "step": step.name, "placement": M.tolist(),
                      "attach_to": match.get(_joint_partner(res, oid, known)), "from": oid})
    return items


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("arm", choices=["jig", "import"])
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    items = from_jig(args.a, args.b, out) if args.arm == "jig" else from_import(args.a, args.b, out)
    (out / "new-parts.json").write_text(json.dumps(items, indent=1))
    print(json.dumps({"ok": True, "new_parts": len(items), "file": str(out / "new-parts.json"),
                      "parts": [{k: v for k, v in i.items() if k != "placement"} for i in items]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
