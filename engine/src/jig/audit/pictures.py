"""One picture per finding with jig.render: a close-up on the problem with the overlap or clearance
drawn as a dimension, the parts involved in colour (exact shape, in the finding's pose),
neighbours in grey and ghosted where they hide it, hidden parts drawn and labelled as hidden."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from jig.audit.context import Ctx


def _pose(f: dict) -> dict | None:
    return f.get("_draw", {}).get("pose") or f.get("pose") or None


def _item(ctx: Ctx, o: str, pose, *, exact: bool, color=None):
    from jig.render.mesh import Mesh

    name = ctx.label(o)
    pl = ctx.placement(o, pose)
    if exact:
        from build123d import Shape

        return {"shape": Shape.cast(ctx.shape(o, placement=pl)), "name": name, "color": color}
    v, t = ctx.snap.local_mesh(ctx.occ[o].component)
    return {"mesh": Mesh(np.asarray(v, dtype=np.float64), np.asarray(t)), "placement": pl, "name": name}


def _wrap(s: str, n: int = 95) -> str:
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + " ..."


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
    caption = f"{f['severity'].upper()} {f['id']}: {_wrap(f['summary'])}"
    if big:
        ctx_ids = [o for o in ctx.robot_ids if o not in set(focus)]
        items_f = [_item(ctx, o, pose, exact=True) for o in focus]
        items_c = [_item(ctx, o, pose, exact=False) for o in ctx_ids]
        scene_view(items_f, items_c, path, context_style="ghost", zoom="focus" if d.get("kind") != "envelope" else "all", title=_wrap(caption, 110))
        return str(path)
    radius = float(np.clip(2.0 * span + 40.0, 40.0, 220.0))
    near = set(ctx.snap.near_point(centre, radius, pose))
    near = [o for o in near if o in ctx.geom_set and o not in set(focus)]
    items = [_item(ctx, o, pose, exact=True) for o in focus] + [_item(ctx, o, pose, exact=False) for o in sorted(near)]
    clearance = (seg[0], seg[1]) if seg and np.linalg.norm(np.subtract(seg[1], seg[0])) > 1e-6 else None
    closeup(items, centre, radius, path, focus=[ctx.label(o) for o in focus], clearance=clearance, caption=caption)
    return str(path)


def write_all(ctx: Ctx, findings: list[dict], out_dir) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    errors = []
    for f in findings:
        try:
            f["picture"] = draw(ctx, f, out_dir)
        except Exception as e:  # noqa: BLE001 - a picture must never hide a finding
            f["picture"] = None
            errors.append({"id": f["id"], "error": re.sub(r"\s+", " ", str(e))[:200]})
    return {"dir": str(out_dir), "written": sum(1 for f in findings if f["picture"]), "errors": errors}
