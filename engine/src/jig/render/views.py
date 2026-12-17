"""Shaded pictures: standard views, a contact sheet, part in the robot, close-up, section,
before and after. Every function writes PNG files and returns paths and timings."""

from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from jig.core import JigError
from jig.render import annotate as an
from jig.render.items import CONTEXT_GREY, PALETTE, Item, as_items
from jig.render.mesh import Mesh
from jig.render.raster import VIEWS, Camera, Frame, Layer, fit_frame, merge_layers, render, unit

CELL_PX = 2.0  # detail under this many final pixels may be dropped (jig.render.lod)

STANDARD = ("iso", "front", "top", "right")
GHOST_OPACITY = 0.22
PNG = {"compress_level": 3}


def camera_for(view) -> Camera:
    """A view name (iso, front, top, right, back, left, bottom) or a direction [x, y, z]."""
    if isinstance(view, Camera):
        return view
    if isinstance(view, str):
        if view not in VIEWS:
            raise JigError("unknown_view", f"no view called {view!r}", view=view,
                           views=sorted(VIEWS))
        return VIEWS[view]
    return Camera(np.asarray(view, dtype=np.float64))


VIEW_BYTES_PER_TRIANGLE = 500  # working memory of one view being drawn (measured: 0.75 GB at 1.5 M)
DRAW_MEMORY_BYTES = 2.4e9  # for the views drawn at once; a whole robot's peak stays under 4 GB


def workers(n_jobs: int, triangles: int) -> int:
    """Threads for drawing several views at once. numpy releases the GIL in the heavy
    steps, so views draw in parallel, as many as fit in DRAW_MEMORY_BYTES."""
    cpus = os.cpu_count() or 1
    cap = int(DRAW_MEMORY_BYTES // max(triangles * VIEW_BYTES_PER_TRIANGLE, 1))
    return max(1, min(n_jobs, cpus, cap, 4))


def _map(fn, jobs: list, triangles: int) -> list:
    n = workers(len(jobs), triangles)
    if n == 1:
        return [fn(j) for j in jobs]
    with ThreadPoolExecutor(n) as ex:
        return list(ex.map(fn, jobs))


def _meshes(items: list[Item]) -> tuple[list[Mesh], float]:
    t = time.perf_counter()
    meshes = [it.mesh() for it in items]
    return meshes, time.perf_counter() - t


def _picture_meshes(items: list[Item], frames_for) -> tuple[list[Mesh], dict, float]:
    """Meshes and frames for items drawn whole. frames_for(point arrays) -> {key: Frame} is given
    each item's outline points (`Item.fit_points`: the full mesh's own extremes), so frames are
    the same whichever mesh is drawn. Snapshot parts then use their lighter picture mesh where
    its cell is under CELL_PX pixels in the closest frame."""
    t = time.perf_counter()
    frames = frames_for([it.fit_points() for it in items])
    cell = CELL_PX / max(f.scale for f in frames.values())
    meshes = [it.mesh(cell_mm=cell) for it in items]
    return meshes, frames, time.perf_counter() - t


def _pts(m) -> np.ndarray:
    return m.vertices if isinstance(m, Mesh) else np.asarray(m)


def _corners(meshes: list) -> np.ndarray:
    """Box corners around meshes or point arrays."""
    lo = np.min([_pts(m).min(axis=0) for m in meshes if len(_pts(m))], axis=0)
    hi = np.max([_pts(m).max(axis=0) for m in meshes if len(_pts(m))], axis=0)
    return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                     for z in (lo[2], hi[2])])


def _size_mm(meshes: list[Mesh]) -> np.ndarray:
    c = _corners(meshes)
    return c.max(axis=0) - c.min(axis=0)


def _fit(meshes: list, cam: Camera, w: int, h: int, margin: float) -> Frame:
    """Frame around meshes or point arrays."""
    pts = np.concatenate([cam.project(_pts(m)) for m in meshes])
    return fit_frame(pts, w, h, margin)


def _layers(items, meshes, default_colors=PALETTE) -> list[Layer]:
    return [Layer(m, it.rgb(default_colors[i % len(default_colors)]), it.opacity,
                  hatch=it.hidden, cull_back=it.closed)
            for i, (it, m) in enumerate(zip(items, meshes))]


def _save(img: Image.Image, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, **PNG)
    return str(path)


def _decorate(img: Image.Image, r, title: str | None, footer: str | None,
              triad: bool = True, scale: bool = True) -> Image.Image:
    d = ImageDraw.Draw(img)
    w, h = img.size
    if title:
        an.title(d, title, w)
    if triad:
        an.axis_triad(d, r.camera, origin=(52, h - 80))
    if scale:
        an.scale_bar(d, r.frame.scale, w, h)
    if footer:
        an.text(d, (w - 14, h - 14), footer, 15, an.MUTED, anchor="rb")
    return img


def _dims(size) -> str:
    return " x ".join(f"{v:.1f}" for v in size) + " mm"


def standard_views(items, out_dir, *, views=STANDARD, size_px: int = 1024, sheet: bool = True,
                   name: str = "part", ssaa: int = 2, legend=None, note: str | None = None,
                   title: str | None = None) -> dict:
    """Isometric, front, top and right views (front, top and right at one common scale),
    with feature edges over the shading, plus a 2 x 2 contact sheet of them.

    legend: optional [(name, rgb 0..255)] drawn on every view; note: one line of small text
    at the bottom left of every view; title: prefix for each view's title.
    Hidden items are hatched and listed in the legend."""
    t0 = time.perf_counter()
    items = as_items(items)
    ortho = [v for v in views if v in ("front", "top", "right", "back", "left", "bottom")]

    def frames_for(meshes):
        frames = {v: _fit(meshes, camera_for(v), size_px, size_px, 48) for v in views}
        if len(ortho) > 1:  # one scale for the flat views so sizes compare by eye
            s = min(frames[v].scale for v in ortho)
            for v in ortho:
                f = frames[v]
                frames[v] = Frame(f.cx, f.cy, s, f.width, f.height)
        return frames

    meshes, frames, t_mesh = _picture_meshes(items, frames_for)
    layers = _layers(items, meshes)
    size = _size_mm([it.fit_points() for it in items])
    out = Path(out_dir)
    pictures, tiles = [], []
    merged = merge_layers(layers)

    def one(v):
        tv = time.perf_counter()
        return render(layers, camera_for(v), frames[v], ssaa=ssaa, merged=merged), time.perf_counter() - tv

    n_tri = sum(len(m.triangles) for m in meshes)
    rasters = _map(one, list(views), n_tri)
    for v, (r, t_render) in zip(views, rasters):
        tv = time.perf_counter()
        vt = v.capitalize() if isinstance(v, str) else None
        img = _decorate(an.to_image(r.color), r, f"{title}: {vt}" if title and vt else (title or vt),
                        _dims(size))
        dd = ImageDraw.Draw(img)
        entries = list(legend or [])
        if any(it.hidden for it in items):
            entries.append(("hidden in CAD (hatched)", (235, 235, 235)))
        if entries:
            an.legend(dd, entries[:16], 16, 44)
        if note:
            an.text(dd, (size_px - 14, 40), note, 14, an.MUTED, anchor="ra")
        path = _save(img, out / f"{name}_{v}.png")
        tiles.append(img)
        pictures.append({"kind": "view", "view": v, "path": path, "triangles": n_tri,
                         "render_s": t_render, "time_s": t_render + time.perf_counter() - tv})
    if sheet and len(tiles) > 1:
        tv = time.perf_counter()
        half = [im.resize((size_px // 2, size_px // 2), Image.LANCZOS) for im in tiles]
        cols = 2 if len(half) <= 4 else 3
        img = an.grid(half, cols, None)
        pictures.append({"kind": "sheet", "views": list(views),
                         "path": _save(img, out / f"{name}_sheet.png"),
                         "time_s": time.perf_counter() - tv})
    return {"pictures": pictures, "size_mm": size.tolist(), "tessellate_s": t_mesh,
            "time_s": time.perf_counter() - t0}


def scene_view(focus, context, out_path, *, view="iso", context_style: str = "ghost",
               size_px: int = 1024, zoom: str = "focus", title: str | None = None,
               ssaa: int = 2, legend=None, note: str | None = None) -> dict:
    """New parts in solid colour, in place among their neighbours drawn ghosted or grey.
    A focus part whose own colour is grey or near-black is drawn in a palette colour.

    zoom: "focus" frames the new parts with some of the robot around them; "all" fits all.
    legend: optional [(name, rgb 0..255)] in place of one line per focus part.
    note: a line of small text at the bottom right. Hidden focus parts are hatched."""
    t0 = time.perf_counter()
    if context_style not in ("ghost", "grey"):
        raise JigError("bad_option", "context_style must be ghost or grey", value=context_style)
    focus, context = as_items(focus), as_items(context)
    if not focus:
        raise JigError("nothing_to_draw", "scene_view needs at least one focus item")
    cam = camera_for(view)
    nf = len(focus)

    def frames_for(meshes):
        fm, cm = meshes[:nf], meshes[nf:]
        if zoom == "all":
            return {"v": _fit(fm + cm, cam, size_px, size_px, 40)}
        corners = cam.project(_corners(fm))
        c = (corners.min(axis=0) + corners.max(axis=0)) / 2
        half = (corners.max(axis=0) - corners.min(axis=0)) / 2
        span = max(half[0], half[1], 1e-3) * 2.4
        return {"v": fit_frame(np.array([[c[0] - span, c[1] - span], [c[0] + span, c[1] + span]]),
                               size_px, size_px, 0)}

    meshes, frames, t1 = _picture_meshes(focus + context, frames_for)
    fmesh, cmesh, frame = meshes[:nf], meshes[nf:], frames["v"]
    t2 = 0.0
    layers = []
    for i, (it, m) in enumerate(zip(focus, fmesh)):
        col = it.rgb(PALETTE[i % len(PALETTE)])
        if np.ptp(col) < 0.25 or col.max() < 0.3:  # grey or near-black: would not stand out
            col = an_rgb(PALETTE[i % len(PALETTE)])
        layers.append(Layer(m, col, 1.0, hatch=it.hidden, cull_back=it.closed))
    grey = an_rgb(CONTEXT_GREY)
    for it, m in zip(context, cmesh):
        if context_style == "ghost":
            layers.append(Layer(m, grey, GHOST_OPACITY, (0.35, 0.37, 0.40), 0.9))
        else:
            layers.append(Layer(m, grey, 1.0, (0.45, 0.47, 0.50), 0.8, cull_back=it.closed))
    r = render(layers, cam, frame, ssaa=ssaa)
    img = an.to_image(r.color)
    title = title or ("In place: " + ", ".join(it.short_name for it in focus))
    band = 34
    if an.text_size(title, 18)[0] > size_px - 28:
        _decorate(img, r, None, None)
        img, band = an.caption_band(img, title, 18, 4)
    else:
        _decorate(img, r, title, None)
    d = ImageDraw.Draw(img)
    entries = [(it.short_name + (" (hidden in CAD, hatched)" if it.hidden else ""),
                tuple(ly.color * 255)) for it, ly in zip(focus, layers)]
    if len(entries) > 14:  # many parts: one line for the rest
        entries = entries[:13] + [(f"and {len(entries) - 13} more", tuple(layers[13].color * 255))]
    entries.append(("robot (ghosted)" if context_style == "ghost" else "robot", tuple(grey * 255)))
    if legend:
        entries = list(legend) + entries[-1:]
    an.legend(d, entries, 16, band + 10)
    if note:
        an.text(d, (size_px - 14, size_px - 14), note, 14, an.MUTED, anchor="rb")
    path = _save(img, Path(out_path))
    return {"pictures": [{"kind": "scene", "view": _view_name(view), "path": path,
                          "time_s": time.perf_counter() - t0}],
            "focus": [it.name for it in focus], "context_parts": len(context),
            "tessellate_s": t1 + t2, "time_s": time.perf_counter() - t0}


def an_rgb(c) -> np.ndarray:
    from jig.render.items import parse_color

    return parse_color(c)


def _view_name(view) -> str | list:
    return view if isinstance(view, str) else [float(x) for x in np.asarray(view).reshape(-1)]


def _auto_view(axis) -> np.ndarray:
    """A direction close to isometric but square to `axis`, so a distance along `axis` is
    drawn at full length."""
    iso = unit(np.array([-1.0, 1.0, -1.0]))
    a = unit(axis)
    d = iso - (iso @ a) * a
    if np.linalg.norm(d) < 1e-6:
        d = np.cross(a, [0.0, 0.0, 1.0])
        if np.linalg.norm(d) < 1e-6:
            d = np.array([0.0, 1.0, 0.0])
    return unit(d)


ISO = unit(np.array([-1.0, 1.0, -1.0]))


def _candidates(axis) -> list[np.ndarray]:
    """View directions to try. With a gap or depth along `axis`: directions square to it
    (so it shows at full length), level and tilted. Without: the six axes and eight
    diagonals."""
    out = []
    if axis is not None:
        a = unit(axis)
        b = unit(_auto_view(a))
        c = np.cross(a, b)
        for k in range(12):
            t = np.radians(30 * k)
            out.append(unit(np.cos(t) * b + np.sin(t) * c))
        return out
    for v in np.eye(3):
        out += [v, -v]
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                out.append(unit(np.array([sx, sy, sz], float)))
    return out


def _view_cost(near, involved, cam, frame, targets, tol) -> tuple[float, bool]:
    """How badly a view hides the points: parts in front of them (ghosted) cost 1 each,
    involved parts in front (they would have to be cut away) cost 4 each. Also says
    whether an involved part covers a point (the point is inside solid material)."""
    small = Frame(frame.cx, frame.cy, frame.scale * 96 / frame.width, 96, 96)
    layers = [Layer(m, np.array([0.5, 0.5, 0.5]), edge_color=None) for _it, m in near]
    r = render(layers, cam, small, ssaa=1)
    cost, buried = 0.0, False
    for p in targets:
        q = cam.project(p)
        x, y = (int(v) for v in small.to_px(q[:2]))
        if not (0 <= x < 96 and 0 <= y < 96):
            cost += 10
            continue
        own = r.owner[y:y + 1, x:x + 1]
        dep = r.depth[y:y + 1, x:x + 1]
        front = {int(o) for o in own[(dep < q[2] - tol) & (own >= 0)].ravel()}
        inv = front & involved
        cost += len(front - involved) + 4 * len(inv)
        buried |= bool(inv)
    return cost + 1.5 * (1 - float(cam.direction @ ISO)), buried


def _inside_box(p, m, pad) -> bool:
    return bool(np.all(p >= m.bbox[0] - pad) and np.all(p <= m.bbox[1] + pad))


def _label_anchor(owner: np.ndarray, layer: int, avoid: list, center) -> np.ndarray | None:
    """A visible pixel of a layer to point a label at: well inside the part's visible area
    (away from its edges), near the middle of the picture, clear of `avoid` points."""
    ys, xs = np.nonzero(owner == layer)
    if len(xs) == 0:
        return None
    if len(xs) > 4000:
        k = np.linspace(0, len(xs) - 1, 4000).astype(int)
        ys, xs = ys[k], xs[k]
    pts = np.column_stack([xs, ys]).astype(float)
    h, w = owner.shape
    inner = np.ones(len(pts), bool)
    for dx, dy in ((10, 0), (-10, 0), (0, 10), (0, -10)):
        x2 = np.clip(xs + dx, 0, w - 1)
        y2 = np.clip(ys + dy, 0, h - 1)
        inner &= owner[y2, x2] == layer
    if inner.any():
        pts = pts[inner]
    cost = np.linalg.norm(pts - np.asarray(center), axis=1) * 0.5
    for a in avoid:
        dist = np.linalg.norm(pts - np.asarray(a), axis=1)
        cost += np.where(dist < 60, 400 - dist * 5, 0)
    return pts[int(np.argmin(cost))]


def _inset_image(inset, inset_pose, near_names, center, radius_mm, px: int, cam_dir=None):
    """A small picture of the whole robot, grey, the parts of the close-up in colour, with
    the close-up region circled."""
    if hasattr(inset, "iter_occurrences"):
        from jig.render.robot import snapshot_items

        items, _info = snapshot_items(inset, inset_pose, color="#c3c8cf")
    else:
        items = as_items(inset)
    if not items:
        return None
    cam = camera_for("iso")

    def frames_for(meshes):
        pts = np.concatenate([cam.project(_pts(m)) for m in meshes] + [
            cam.project(np.asarray(center)[None])])
        return {"v": fit_frame(pts, px, px, 14)}

    meshes, frames, _t = _picture_meshes(items, frames_for)
    frame = frames["v"]
    hl = {n.lower() for n in near_names}
    layers = []
    for it, m in zip(items, meshes):
        on = it.name.lower() in hl or it.short_name.lower() in hl
        layers.append(Layer(m, an_rgb(PALETTE[0] if on else "#c3c8cf"), 1.0,
                            (0.45, 0.47, 0.5) if not on else (0.2, 0.2, 0.2), 0.6, cull_back=it.closed))
    r = render(layers, cam, frame, ssaa=1, edge_width_px=1.0)
    img = an.to_image(r.color)
    d = ImageDraw.Draw(img)
    q = frame.to_px(cam.project(np.asarray(center, float))[:2])
    rr = max(radius_mm * frame.scale, 7)
    d.ellipse([q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr], outline=an.ACCENT, width=3)
    d.rectangle([0, 0, px - 1, px - 1], outline=an.MUTED, width=1)
    an.text(d, (6, 4), "where on the robot", 13, an.MUTED)
    return img


def closeup(items, center_mm, radius_mm: float, out_path, *, view="auto", focus=None,
            clearance=None, caption: str | None = None, marker: bool = True,
            size_px: int = 1024, ssaa: int = 2, labels: bool = True, inset=None,
            inset_pose=None, cut: str = "auto") -> dict:
    """Camera aimed at `center_mm`, showing a sphere of `radius_mm` around it.

    focus: names of items drawn in solid colour and labelled; the others are drawn grey.
    clearance: (p1, p2) in mm: drawn as a dimension line labelled with the distance.
    view: "auto" chooses from the geometry: square to the clearance (or overlap depth) and
        with the fewest parts in front of the points; parts that still hide them are ghosted.
    cut: "auto" cuts away everything nearer than the centre when the centre lies inside a
        part (an overlap), "always", or "never". Cut faces show in a darker shade.
    labels: a short label on each focus part (hidden parts say so).
    inset: the whole robot (a loaded snapshot, or items) for a small locator picture with
        the close-up region circled; inset_pose: its pose (default: the saved pose).
    caption: wrapped over up to four lines across the top."""
    t0 = time.perf_counter()
    items = as_items(items)
    center = np.asarray(center_mm, dtype=np.float64)
    if radius_mm <= 0:
        raise JigError("bad_radius", "radius_mm must be positive", radius_mm=radius_mm)
    if cut not in ("auto", "always", "never"):
        raise JigError("bad_option", "cut must be auto, always or never", value=cut)
    p1 = p2 = None
    if clearance is not None:
        p1, p2 = (np.asarray(p, dtype=np.float64) for p in clearance)
    near = []
    for it in items:
        m = it.mesh()
        lo, hi = m.bbox
        gap = np.linalg.norm(np.maximum(0, np.maximum(lo - center, center - hi)))
        if gap <= radius_mm * 1.5:
            near.append((it, m))
    focus = set(focus or [])
    targets = [p1, p2] if clearance is not None else [center]
    if clearance is not None:  # test points in the open gap, just off each surface
        targets = [p1 + (p2 - p1) * 0.2, (p1 + p2) / 2, p2 + (p1 - p2) * 0.2]
    pad = radius_mm * 0.02
    ends = [p1, p2] if clearance is not None else [center]
    involved = {i for i, (it, m) in enumerate(near) if it.name in focus or any(
        _inside_box(p, m, pad) for p in ends)}
    scale = (size_px / 2 - 40) / radius_mm

    def frame_for(cam):
        c = cam.project(center)
        return Frame(float(c[0]), float(c[1]), scale, size_px, size_px)

    tol = max(radius_mm * 0.02, 4.0 / scale)
    buried = False
    chose = None
    if view == "auto":
        axis = (p2 - p1) if clearance is not None and np.linalg.norm(p2 - p1) > 1e-9 else None
        best = None
        for dvec in _candidates(axis):
            cam_try = Camera(dvec)
            cost, bur = _view_cost(near, involved, cam_try, frame_for(cam_try), targets, tol)
            if best is None or cost < best[0] - 1e-9:
                best = (cost, dvec, bur)
        view, buried, chose = best[1], best[2], round(best[0], 3)
    cam = camera_for(view)
    frame = frame_for(cam)
    if view is not None and not isinstance(view, str) and chose is None:
        _c, buried = _view_cost(near, involved, cam, frame, targets, tol)
    clip = None
    if cut == "always" or (cut == "auto" and buried):
        clip = (center - cam.direction * tol, -cam.direction)  # keep what lies beyond the point
    ghosted: set[int] = set()
    hatch_any = False
    for _ in range(3):  # ghost whatever hides the points of interest, then redraw
        layers = []
        for i, (it, m) in enumerate(near):
            if i in ghosted:
                layers.append(Layer(m, an_rgb(CONTEXT_GREY), GHOST_OPACITY, (0.35, 0.37, 0.4),
                                    0.9))
            elif focus and it.name not in focus:
                layers.append(Layer(m, an_rgb(CONTEXT_GREY), 1.0, (0.40, 0.42, 0.45),
                                    hatch=it.hidden))
            else:
                layers.append(Layer(m, it.rgb(PALETTE[i % len(PALETTE)]), it.opacity,
                                    hatch=it.hidden))
            hatch_any |= layers[-1].hatch and i not in ghosted
        r = render(layers, cam, frame, ssaa=ssaa, clip=clip,
                   back_color="layer" if clip is not None else None)
        hiding = set()
        for p in targets:
            q = cam.project(p)
            x, y = (int(v) for v in frame.to_px(q[:2]))
            if 0 <= x < size_px and 0 <= y < size_px:
                ys, xs = slice(max(y - 2, 0), y + 3), slice(max(x - 2, 0), x + 3)
                depth, own = r.depth[ys, xs], r.owner[ys, xs]
                hiding |= {int(o) for o in own[(depth < q[2] - tol) & (own >= 0)].ravel()}
        hiding -= involved
        if not hiding - ghosted:
            break
        ghosted |= hiding
    img = an.to_image(r.color)
    d = ImageDraw.Draw(img)
    result = {"kind": "closeup", "view": _view_name(view)}
    marks = []
    if clearance is not None:
        dist = float(np.linalg.norm(p2 - p1))
        q1, q2 = frame.to_px(cam.project(p1)[:2]), frame.to_px(cam.project(p2)[:2])
        for q in (q1, q2):
            d.ellipse([q[0] - 6, q[1] - 6, q[0] + 6, q[1] + 6], outline=an.ACCENT, width=3)
        if np.linalg.norm(q2 - q1) > 30:
            an.dimension(d, q1, q2, f"{dist:.2f} mm", 0, size=20, fill=an.ACCENT, extension=False)
        else:  # too short on screen for arrows inside: label beside it
            d.line([tuple(q1), tuple(q2)], fill=an.ACCENT, width=3)
            an.text(d, tuple((q1 + q2) / 2 + np.array([14, -14])), f"{dist:.2f} mm", 20,
                    an.ACCENT, anchor="ld")
        result["clearance_mm"] = dist
        marks = [q1, q2, (q1 + q2) / 2]
    elif marker:
        q = frame.to_px(cam.project(center)[:2])
        rr = 18
        d.ellipse([q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr], outline=an.ACCENT, width=3)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            d.line([(q[0] + dx * rr * 0.5, q[1] + dy * rr * 0.5),
                    (q[0] + dx * rr * 1.6, q[1] + dy * rr * 1.6)], fill=an.ACCENT, width=3)
        marks = [q]
    # caption band first, so labels and the inset keep clear of it
    band = 0
    if caption:
        img, band = an.caption_band(img, caption, 20, 4)
        d = ImageDraw.Draw(img)
    busy = r.ink.copy()
    busy[:band + 4] = True
    placer = an.LabelPlacer(busy)
    for m in marks:
        placer.reserve((m[0] - 60, m[1] - 22, m[0] + 60, m[1] + 22))
    inset_px = int(size_px * 0.27)
    inset_box = (size_px - inset_px - 10, size_px - inset_px - 10, size_px - 10, size_px - 10)
    if inset is not None:
        placer.reserve(inset_box)
    placer.reserve((0, size_px - 110, 200, size_px))  # triad and scale bar
    labelled = []
    if labels:
        order = sorted(involved | {i for i, (it, _m) in enumerate(near) if it.name in focus})
        seen_names: set[str] = set()
        for i in order:
            it = near[i][0]
            if it.short_name in seen_names or len(seen_names) >= 6:
                continue  # one label per name (four field tiles get one "Field Tile")
            a = _label_anchor(r.owner, i, marks, (size_px / 2, size_px / 2))
            if a is None and r.ghost_owner is not None:  # see-through part
                a = _label_anchor(r.ghost_owner, i, marks, (size_px / 2, size_px / 2))
            if a is None:
                continue
            txt = it.short_name + (" (hidden in CAD)" if it.hidden else "")
            col = tuple(int(c) for c in np.clip(it.rgb(PALETTE[i % len(PALETTE)]) * 255 * 0.7, 0,
                                                255))
            an.callout(d, placer, a, txt, 17, col, bounds=(4, band + 4, size_px - 4,
                                                           size_px - 4))
            labelled.append(txt)
            seen_names.add(it.short_name)
    _decorate(img, r, None, None)
    notes = []
    if hatch_any:
        notes.append("hatched: hidden in the CAD's saved view (still on the robot)")
    if clip is not None:
        notes.append("cut away in front of the point (cut faces darker)")
    if ghosted:
        notes.append("see-through: parts in front")
    if notes:
        y = size_px - 12
        x = 200
        for n in reversed(notes):
            an.text(d, (x, y), n, 14, an.MUTED, anchor="lb")
            y -= 19
    if inset is not None:
        names = [near[i][0].name for i in involved] + [near[i][0].short_name for i in involved]
        small = _inset_image(inset, inset_pose, names, center, radius_mm, inset_px)
        if small is not None:
            img.paste(small, inset_box[:2])
    result["path"] = _save(img, Path(out_path))
    result["time_s"] = time.perf_counter() - t0
    return {"pictures": [result], "parts_drawn": len(near),
            "ghosted": sorted(near[i][0].name for i in ghosted), "labels": labelled,
            "cut": clip is not None, "view_direction": [float(x) for x in cam.direction],
            "time_s": result["time_s"],
            **({"clearance_mm": result["clearance_mm"]} if "clearance_mm" in result else {})}


def _cut_exact(shape, point, normal):
    """Keep the side of `shape` behind the plane (opposite the normal). Returns (kept, caps)
    where caps are the faces lying in the cut plane."""
    import build123d as bd

    plane = bd.Plane(origin=tuple(point), z_dir=tuple(normal))
    kept = shape.split(plane, keep=bd.Keep.BOTTOM)
    if kept is None:
        return None, []
    kept = kept if isinstance(kept, bd.Shape) else bd.Compound(list(kept))
    caps = []
    n = unit(normal)
    for f in kept.faces():
        if f.geom_type != bd.GeomType.PLANE:
            continue
        fn = np.array(tuple(f.normal_at()))
        if abs(abs(fn @ n) - 1) < 1e-6 and abs((np.array(tuple(f.center())) - point) @ n) < 1e-6:
            caps.append(f)
    return kept, caps


def section_view(items, out_path, plane_point_mm, plane_normal_mm, *, size_px: int = 1024,
                 ssaa: int = 2, label: str = "A-A") -> dict:
    """Cut by a plane: a straight-on section (cut faces hatched) beside a 3D cut-away.
    Material on the normal's side of the plane is removed."""
    from jig.render.mesh import tessellate

    t0 = time.perf_counter()
    items = as_items(items)
    p0 = np.asarray(plane_point_mm, dtype=np.float64)
    n = unit(plane_normal_mm)
    layers, cap_layers, clip_needed = [], [], False
    for i, it in enumerate(items):
        col = it.rgb(PALETTE[i % len(PALETTE)])
        shape = it.shape
        if shape is None:  # raw mesh: clip while drawing, insides shown as caps
            layers.append(Layer(it.mesh(), col, it.opacity))
            clip_needed = True
            continue
        kept, caps = _cut_exact(shape, p0, n)
        if kept is None or not kept.faces():
            continue
        import build123d as bd

        body = [f for f in kept.faces()
                if not any(f.wrapped.IsSame(c.wrapped) for c in caps)] if caps else []
        layers.append(Layer(tessellate(bd.Compound(body) if body else kept), col, it.opacity))
        if caps:
            cap_layers.append(len(layers))
            layers.append(Layer(tessellate(bd.Compound(caps)), col * 0.55 + 0.25, 1.0))
    if not layers:
        raise JigError("section_empty", "nothing is left behind the section plane",
                       plane_point_mm=p0.tolist(), plane_normal_mm=n.tolist())
    up = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
    flat_cam = Camera(-n, up)
    # oblique: turn 35 degrees about up and tilt 25 degrees so depth shows
    right = flat_cam.right
    d = unit(-n * np.cos(np.radians(35)) + right * np.sin(np.radians(35)))
    d = unit(d - up * np.tan(np.radians(25)))
    obl_cam = Camera(d, up)
    panel = int(size_px * 0.75)
    meshes = [ly.mesh for ly in layers]
    pics = []
    clip = (p0, n) if clip_needed else None
    back = (0.45, 0.47, 0.5) if clip_needed else None
    for cam, cap in ((flat_cam, f"Section {label}"), (obl_cam, f"Section {label}, cut-away")):
        frame = _fit(meshes, cam, panel, panel, 40)
        r = render(layers, cam, frame, ssaa=ssaa, clip=clip, back_color=back)
        col = r.color.copy()
        hatch = np.isin(r.owner, cap_layers)
        yy, xx = np.mgrid[0:panel, 0:panel]
        lines = ((xx + yy) % 9) < 1.6
        col[hatch & lines] = col[hatch & lines] * 0.35
        img = an.to_image(col)
        _decorate(img, r, None, None, triad=True, scale=True)
        pics.append((img, cap))
    sheet = an.grid([p[0] for p in pics], 2, [p[1] for p in pics])
    path = _save(sheet, Path(out_path))
    return {"pictures": [{"kind": "section", "path": path, "time_s": time.perf_counter() - t0}],
            "plane_point_mm": p0.tolist(), "plane_normal_mm": n.tolist(),
            "cut_faces": len(cap_layers), "time_s": time.perf_counter() - t0}


def before_after(before, after, out_path, *, view="iso", size_px: int = 1024,
                 ssaa: int = 2, captions=("Before", "After")) -> dict:
    """The same view of two versions side by side, at one scale, for edits."""
    t0 = time.perf_counter()
    b_items, a_items = as_items(before), as_items(after)
    bm, t1 = _meshes(b_items)
    am, t2 = _meshes(a_items)
    cam = camera_for(view)
    panel = int(size_px * 0.75)
    frame = _fit(bm + am, cam, panel, panel, 40)
    tiles = []
    for items, meshes, cap in ((b_items, bm, captions[0]), (a_items, am, captions[1])):
        r = render(_layers(items, meshes), cam, frame, ssaa=ssaa)
        img = _decorate(an.to_image(r.color), r, None, _dims(_size_mm(meshes)))
        tiles.append(img)
    sheet = an.grid(tiles, 2, list(captions))
    path = _save(sheet, Path(out_path))
    return {"pictures": [{"kind": "before_after", "view": _view_name(view), "path": path,
                          "time_s": time.perf_counter() - t0}],
            "size_before_mm": _size_mm(bm).tolist(), "size_after_mm": _size_mm(am).tolist(),
            "tessellate_s": t1 + t2, "time_s": time.perf_counter() - t0}
