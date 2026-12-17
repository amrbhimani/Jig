"""Write new-parts.json for check.py, from either arm's output.

    python new_parts.py jig BRIEF_JSON PARTS_DIR -o OUT_DIR
        Jig arm: every placed part in the brief, built from its part file in PARTS_DIR.
    python new_parts.py import ROBOT_SNAPSHOT RESULT_SNAPSHOT -o OUT_DIR
        Fusion arm: the occurrences of a re-import of the robot copy (prepared snapshot) that the
        fixture robot does not have, each with its exact shape, its placement, and the existing
        occurrence it is jointed to.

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

    known = set(base.occurrences)
    new = [oid for oid, o in res.occurrences.items() if oid not in known and res.components[o.component].geometry is not None]
    items = []
    for i, oid in enumerate(sorted(new)):
        comp = res.occurrences[oid].component
        shape = Shape.cast(res.local_shape(comp))
        step = out / f"new-{i + 1}.step"
        export_step(shape, str(step))
        M = np.asarray(res.placement(oid), float).reshape(-1)
        items.append({"name": res.occurrences[oid].name, "step": step.name, "placement": M.tolist(),
                      "attach_to": _joint_partner(res, oid, known), "from": oid})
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
