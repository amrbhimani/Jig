"""The picture set of spec 6.5 in one call: the new parts alone with labelled features, the
parts in place in the robot with neighbours shown, a close-up of the tightest clearance (or
the lowest margin), and before and after for an edit. Plus one sheet of them (every new part's
drawing, in place, close-up), small enough to send to a phone."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
from PIL import Image

from jig.core import JigError
from jig.render import annotate as an
from jig.render.items import PALETTE, Item, as_items

NEIGHBOUR_MM = 40.0


def _box(items: list[Item]) -> tuple[np.ndarray, np.ndarray]:
    lo = np.min([it.mesh().bbox[0] for it in items], axis=0)
    hi = np.max([it.mesh().bbox[1] for it in items], axis=0)
    return lo, hi


def picture_set(parts, out_dir, *, robot=None, pose=None, context=None, tightest=None,
                margin=None, before=None, holes=None, labels=None, name: str = "set",
                size_px: int = 1024) -> dict:
    """Draw the three pictures (and before/after) for a presented result.

    parts: the new parts: items with exact shapes, each with its `placement` in the robot
        frame (omit it when there is no robot).
    robot: a loaded snapshot (or its folder): neighbours come from it, drawn ghosted, and the
        close-up gets a small whole-robot locator. pose: the robot's pose (default saved).
    context: neighbour items, instead of (or with no) robot.
    tightest: {"points_mm": [p1, p2], "clearance_mm", "parts": [names], "pose"?, "label"?}
        - the close-up's dimension. Or margin: {"point_mm", "part" (name), "text"} - a
        close-up on the lowest-margin spot. tightest wins when both are given.
    before: {part name: shape or item} for parts that an edit changed.
    holes: {part name: [measure's hole dicts]} so labels match the checks' hole numbers;
        labels: {part name: [{"name", "point"/"face", "normal"?}]} named features.
    Returns {"pictures": [...], "sheet": path, "time_s"}; each picture has a "kind":
    parts, in_place, closeup_clearance or closeup_margin, before_after."""
    from jig.render.drawing import line_drawing
    from jig.render.views import before_after, closeup, scene_view

    t0 = time.perf_counter()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    parts = as_items(parts)
    if not parts:
        raise JigError("nothing_to_draw", "picture_set needs at least one new part")
    for i, it in enumerate(parts):
        if it.color is None:
            it.color = PALETTE[i % len(PALETTE)]
    snap = robot
    if isinstance(snap, (str, Path)):
        from jig.snapshot.loader import load

        snap = load(snap)
    pics: list[dict] = []
    keys: dict[str, str] = {}

    # 1. each part alone, in its own frame, holes and named features labelled
    for it in parts:
        alone = Item(it.geom, it.name, it.color)
        if alone.shape is None:
            continue
        r = line_drawing(alone, out, name=_slug(it.name), size_px=size_px,
                         holes=(holes or {}).get(it.name, True),
                         labels=(labels or {}).get(it.name))
        pics.append({"kind": "parts", "part": it.name, "path": r["pictures"][0]["path"],
                     "svg": r["pictures"][0].get("svg"), "holes": r["holes"],
                     "hole_groups": r["hole_groups"]})
        keys.setdefault("parts", []).append((it.short_name, r["pictures"][0]["path"]))

    # 2. in place among the neighbours
    neighbours = list(as_items(context)) if context is not None else []
    if snap is not None:
        from jig.render.robot import snapshot_items

        neighbours += snapshot_items(snap, pose, color="#b9bec6")[0]
    if neighbours:
        r = scene_view(parts, neighbours, out / f"{name}-in-place.png", size_px=size_px,
                       title="New parts in place: " + ", ".join(it.short_name for it in parts),
                       note=("pose: " + ", ".join(f"{k} {v:g}" for k, v in pose.items()))
                       if pose else None)
        pics.append({"kind": "in_place", "path": r["pictures"][0]["path"],
                     "neighbours": len(neighbours)})
        keys["in_place"] = r["pictures"][0]["path"]

    # 3. close-up of the tightest clearance, or the lowest margin
    if tightest is not None:
        p1, p2 = (np.asarray(p, float) for p in tightest["points_mm"])
        dist = float(tightest.get("clearance_mm", np.linalg.norm(p2 - p1)))
        mid = (p1 + p2) / 2
        radius = float(np.clip(4 * dist + 15, 15, 120))
        names = list(tightest.get("parts") or [])
        items = list(parts) + [n for n in neighbours if _near(n, mid, radius * 1.5)]
        cpose = tightest.get("pose") or pose
        cap = tightest.get("label") or (
            f"Tightest clearance: {dist:.2f} mm between {' and '.join(names) or 'the parts'}"
            + (", " + ", ".join(f"{k} {v:g}" for k, v in cpose.items()) if cpose else
               ", saved pose"))
        r = closeup(items, mid, radius, out / f"{name}-closeup.png", size_px=size_px,
                    clearance=(p1, p2), focus=[it.name for it in items if it.name in names
                                               or any(it is q for q in parts)],
                    caption=cap, inset=snap if snap is not None else (neighbours + parts),
                    inset_pose=cpose)
        pics.append({"kind": "closeup_clearance", "path": r["pictures"][0]["path"],
                     "clearance_mm": dist})
        keys["closeup"] = r["pictures"][0]["path"]
    elif margin is not None:
        pt = np.asarray(margin["point_mm"], float)
        target = [it for it in parts if it.name == margin.get("part")] or parts[:1]
        lo, hi = _box(target)
        radius = float(np.clip(0.35 * np.linalg.norm(hi - lo), 12, 120))
        r = closeup(list(parts), pt, radius, out / f"{name}-closeup.png", size_px=size_px,
                    focus=[it.name for it in target], caption=margin.get("text"),
                    inset=snap if snap is not None else (neighbours + parts) or None,
                    inset_pose=pose)
        pics.append({"kind": "closeup_margin", "path": r["pictures"][0]["path"]})
        keys["closeup"] = r["pictures"][0]["path"]

    # before and after, per edited part
    for pname, old in (before or {}).items():
        new = next((it for it in parts if it.name == pname), None)
        if new is None:
            raise JigError("unknown_part", f"before/after names {pname!r}, not one of the parts",
                           part=pname, parts=[it.name for it in parts])
        old_item = as_items(old)[0]
        r = before_after(Item(old_item.geom, pname, new.color), Item(new.geom, pname, new.color),
                         out / f"{name}-before-after-{_slug(pname)}.png", size_px=size_px)
        pics.append({"kind": "before_after", "part": pname, "path": r["pictures"][0]["path"],
                     "size_before_mm": r["size_before_mm"], "size_after_mm": r["size_after_mm"]})

    sheet = _sheet(keys, out / f"{name}-sheet.png")
    return {"pictures": pics, "sheet": sheet, "time_s": time.perf_counter() - t0}


def _near(it: Item, p, d) -> bool:
    lo, hi = it.mesh().bbox
    return float(np.linalg.norm(np.maximum(0, np.maximum(lo - p, p - hi)))) <= d


def _slug(s: str) -> str:
    import re

    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "part"


def _sheet(keys: dict, path: Path) -> str | None:
    """The pictures side by side, 640 px tiles with a caption over each: every new part's drawing,
    then the parts in place, then the close-up. Up to three tiles a row (two rows of two for four),
    so a phone shows each tile large enough to read."""
    return sheet(keys, path)


def sheet(keys: dict, path) -> str | None:
    """keys: {"parts": [(name, png), ...], "in_place": png, "closeup": png}; any may be missing."""
    order: list[tuple[str, str]] = []
    parts = keys.get("parts") or []
    for i, (pname, png) in enumerate(parts):
        order.append((png, f"1. {pname}, features labelled" if len(parts) > 1 else "1. The new part, features labelled"))
    if keys.get("in_place"):
        order.append((keys["in_place"], "2. In place in the robot"))
    if keys.get("closeup"):
        order.append((keys["closeup"], "3. Close-up of the tightest spot"))
    tiles, caps = [], []
    for png, cap in order:
        im = Image.open(png).convert("RGB")
        im.thumbnail((640, 640), Image.LANCZOS)
        canvas = Image.new("RGB", (640, 640), (255, 255, 255))
        canvas.paste(im, ((640 - im.width) // 2, (640 - im.height) // 2))
        tiles.append(canvas)
        caps.append(cap)
    if not tiles:
        return None
    cols = 2 if len(tiles) == 4 else min(3, len(tiles))
    img = an.grid(tiles, cols, caps)
    img.save(path, compress_level=3)
    return str(path)
