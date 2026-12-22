"""One picture per finding with jig.render: a close-up on the problem in the finding's pose, the
parts involved in colour (exact shape), neighbours in grey and ghosted where they hide it. A
clearance or depth is drawn as a dimension; an overlap is drawn as a red solid with the parts
around it see-through, since it lies inside both. The parts involved are labelled, parts nearer
the camera than the problem are cut away when they would hide it, a small picture of the whole
robot in the same pose marks where it is, and the caption is the whole finding, wrapped."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from jig.audit.context import Ctx


def _pose(f: dict) -> dict | None:
    return f.get("_draw", {}).get("pose") or f.get("pose") or None


OVERLAP_RGB = "#e01b24"
SEE_THROUGH = 0.3
MAX_OVERLAP_PARTS = 6


def _item(ctx: Ctx, o: str, pose, *, exact: bool, color=None, opacity: float = 1.0):
    from jig.render.mesh import Mesh

    name = ctx.label(o)
    pl = ctx.placement(o, pose)
    if exact:
        from build123d import Shape

        return {"shape": Shape.cast(ctx.shape(o, placement=pl)), "name": name, "color": color, "opacity": opacity}
    v, t = ctx.snap.local_mesh(ctx.occ[o].component)
    return {"mesh": Mesh(np.asarray(v, dtype=np.float64), np.asarray(t)), "placement": pl, "name": name}


def _overlaps(ctx: Ctx, parts: list[str], pose) -> list:
    """The shared solids of the parts, pairwise, in the pose (red items)."""
    from build123d import Shape

    from jig.audit import shared

    out = []
    parts = parts[:MAX_OVERLAP_PARTS]
    for i, a in enumerate(parts):
        for b in parts[i + 1 :]:
            o = shared.overlap(ctx, a, b, ctx.placement(a, pose), ctx.placement(b, pose))
            if o.overlapping and o.shape is not None:  # known from the meshes only: the parts and the dimension show it
                out.append({"shape": Shape.cast(o.shape), "name": f"overlap {len(out) + 1}", "color": OVERLAP_RGB})
    return out


def draw(ctx: Ctx, f: dict, out_dir: Path) -> str | None:
    from jig.render import closeup, scene_view

    d = f.get("_draw") or {}
    pose = _pose(f)
    focus = [p for p in (d.get("focus") or f["parts"]) if p in ctx.geom_set][:12]
    if not focus:
        return None
    path = out_dir / f"{f['id']}.png"
    seg = d.get("segment")
    centre = d.get("centre")
    if centre is None and seg is None:
        lo, hi = [], []
        for o in focus:
            from jig.audit import geom

            a, b = geom.bbox(ctx.shape(o, pose))
            lo.append(a)
            hi.append(b)
        centre = ((np.min(lo, axis=0) + np.max(hi, axis=0)) / 2).tolist()
        span = float(np.linalg.norm(np.max(hi, axis=0) - np.min(lo, axis=0)))
    else:
        span = float(np.linalg.norm(np.subtract(seg[1], seg[0]))) if seg else 10.0
        if centre is None:
            centre = ((np.asarray(seg[0]) + np.asarray(seg[1])) / 2).tolist()
    big = d.get("kind") in ("part", "parts", "envelope")
    # jig.render's caption font has no superscript three (the report keeps mm³)
    caption = f"{f['severity'].upper()} {f['id']}: {f['summary']}".replace("³", "3").replace("²", "2")
    if big:
        ctx_ids = [o for o in ctx.robot_ids if o not in set(focus)]
        items_f = [_item(ctx, o, pose, exact=True) for o in focus]
        items_c = [_item(ctx, o, pose, exact=False) for o in ctx_ids]
        scene_view(items_f, items_c, path, context_style="ghost", zoom="focus" if d.get("kind") != "envelope" else "all", title=caption)
        return str(path)
    radius = d.get("radius") or float(np.clip(2.0 * span + 40.0, 40.0, 220.0))
    near = set(ctx.snap.near_point(centre, radius, pose))
    near = [o for o in near if o in ctx.geom_set and o not in set(focus)]
    red = _overlaps(ctx, focus, pose) if d.get("overlap") else []
    see = SEE_THROUGH if red else 1.0
    items = red + [_item(ctx, o, pose, exact=True, opacity=see) for o in focus] + [_item(ctx, o, pose, exact=False) for o in sorted(near)]
    names = [it["name"] for it in red] + [ctx.label(o) for o in focus]
    clearance = (seg[0], seg[1]) if seg and np.linalg.norm(np.subtract(seg[1], seg[0])) > 1e-6 else None
    closeup(items, centre, radius, path, view=d.get("view", "auto"), focus=names, clearance=clearance, caption=caption,
            labels=True, cut="auto", inset=ctx.snap, inset_pose=pose or None)
    return str(path)


def write_all(ctx: Ctx, findings: list[dict], out_dir) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    errors, not_drawn = [], 0
    for f in findings:  # most serious first
        if ctx.past_stop():
            f["picture"] = None
            not_drawn += 1
            continue
        try:
            f["picture"] = draw(ctx, f, out_dir)
        except Exception as e:  # noqa: BLE001 - a picture must never hide a finding
            f["picture"] = None
            errors.append({"id": f["id"], "error": re.sub(r"\s+", " ", str(e))[:200]})
    if not_drawn:
        ctx.note_cut("pictures", not_drawn)
    return {"dir": str(out_dir), "written": sum(1 for f in findings if f["picture"]), "errors": errors,
            **({"not_drawn": not_drawn} if not_drawn else {})}
