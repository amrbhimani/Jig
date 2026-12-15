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
from jig.render.raster import VIEWS, Camera, Frame, Layer, fit_frame, render, unit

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


def workers(n_jobs: int, triangles: int) -> int:
    """Threads for drawing several views at once. numpy releases the GIL in the heavy
    steps, so views draw in parallel; big scenes use fewer threads to cap memory."""
    cpus = os.cpu_count() or 1
    cap = 4 if triangles < 100_000 else 2
    return max(1, min(n_jobs, cpus, cap))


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


def _corners(meshes: list[Mesh]) -> np.ndarray:
    lo = np.min([m.bbox[0] for m in meshes], axis=0)
    hi = np.max([m.bbox[1] for m in meshes], axis=0)
    return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                     for z in (lo[2], hi[2])])


def _size_mm(meshes: list[Mesh]) -> np.ndarray:
    c = _corners(meshes)
    return c.max(axis=0) - c.min(axis=0)


def _fit(meshes: list[Mesh], cam: Camera, w: int, h: int, margin: float) -> Frame:
    pts = np.concatenate([cam.project(m.vertices) for m in meshes])
    return fit_frame(pts, w, h, margin)


def _layers(items, meshes, default_colors=PALETTE) -> list[Layer]:
    return [Layer(m, it.rgb(default_colors[i % len(default_colors)]), it.opacity)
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
                   name: str = "part", ssaa: int = 2) -> dict:
    """Isometric, front, top and right views (front, top and right at one common scale),
    with feature edges over the shading, plus a 2 x 2 contact sheet of them."""
    t0 = time.perf_counter()
    items = as_items(items)
    meshes, t_mesh = _meshes(items)
    layers = _layers(items, meshes)
    size = _size_mm(meshes)
    out = Path(out_dir)
    frames = {v: _fit(meshes, camera_for(v), size_px, size_px, 48) for v in views}
    ortho = [v for v in views if v in ("front", "top", "right", "back", "left", "bottom")]
    if len(ortho) > 1:  # one scale for the flat views so sizes compare by eye
        s = min(frames[v].scale for v in ortho)
        for v in ortho:
            f = frames[v]
            frames[v] = Frame(f.cx, f.cy, s, f.width, f.height)
    pictures, tiles = [], []

    def one(v):
        tv = time.perf_counter()
        return render(layers, camera_for(v), frames[v], ssaa=ssaa), time.perf_counter() - tv

    rasters = _map(one, list(views), sum(len(m.triangles) for m in meshes))
    for v, (r, t_render) in zip(views, rasters):
        tv = time.perf_counter()
        img = _decorate(an.to_image(r.color), r, v.capitalize() if isinstance(v, str) else None,
                        _dims(size))
        path = _save(img, out / f"{name}_{v}.png")
        tiles.append(img)
        pictures.append({"kind": "view", "view": v, "path": path,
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
               ssaa: int = 2) -> dict:
    """New parts in solid colour, in place among their neighbours drawn ghosted or grey.
    A focus part whose own colour is grey or near-black is drawn in a palette colour.

    zoom: "focus" frames the new parts with some of the robot around them; "all" fits all."""
    t0 = time.perf_counter()
    if context_style not in ("ghost", "grey"):
        raise JigError("bad_option", "context_style must be ghost or grey", value=context_style)
    focus, context = as_items(focus), as_items(context)
    if not focus:
        raise JigError("nothing_to_draw", "scene_view needs at least one focus item")
    fmesh, t1 = _meshes(focus)
    cmesh, t2 = _meshes(context)
    cam = camera_for(view)
    layers = []
    for i, (it, m) in enumerate(zip(focus, fmesh)):
        col = it.rgb(PALETTE[i % len(PALETTE)])
        if np.ptp(col) < 0.25 or col.max() < 0.3:  # grey or near-black: would not stand out
            col = an_rgb(PALETTE[i % len(PALETTE)])
        layers.append(Layer(m, col, 1.0))
    grey = an_rgb(CONTEXT_GREY)
    for m in cmesh:
        if context_style == "ghost":
            layers.append(Layer(m, grey, GHOST_OPACITY, (0.35, 0.37, 0.40), 0.9))
        else:
            layers.append(Layer(m, grey, 1.0, (0.45, 0.47, 0.50), 0.8))
    if zoom == "all":
        frame = _fit(fmesh + cmesh, cam, size_px, size_px, 40)
    else:
        corners = cam.project(_corners(fmesh))
        c = (corners.min(axis=0) + corners.max(axis=0)) / 2
        half = (corners.max(axis=0) - corners.min(axis=0)) / 2
        span = max(half[0], half[1], 1e-3) * 2.4
        frame = fit_frame(np.array([[c[0] - span, c[1] - span], [c[0] + span, c[1] + span]]),
                          size_px, size_px, 0)
    r = render(layers, cam, frame, ssaa=ssaa)
    img = an.to_image(r.color)
    _decorate(img, r, title or ("In place: " + ", ".join(it.name for it in focus)), None)
    d = ImageDraw.Draw(img)
    entries = [(it.name, tuple(ly.color * 255)) for it, ly in zip(focus, layers)]
    entries.append(("robot (ghosted)" if context_style == "ghost" else "robot", tuple(grey * 255)))
    an.legend(d, entries, 16, 44)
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


def closeup(items, center_mm, radius_mm: float, out_path, *, view="auto", focus=None,
            clearance=None, caption: str | None = None, marker: bool = True,
            size_px: int = 1024, ssaa: int = 2) -> dict:
    """Camera aimed at `center_mm`, showing a sphere of `radius_mm` around it.

    focus: names of items drawn in solid colour; the others are drawn grey.
    clearance: (p1, p2) in mm: drawn as a dimension line labelled with the distance.
    Parts that hide the point (or the clearance ends) from the camera are ghosted."""
    t0 = time.perf_counter()
    items = as_items(items)
    center = np.asarray(center_mm, dtype=np.float64)
    if radius_mm <= 0:
        raise JigError("bad_radius", "radius_mm must be positive", radius_mm=radius_mm)
    if clearance is not None:
        p1, p2 = (np.asarray(p, dtype=np.float64) for p in clearance)
    if view == "auto":
        view = _auto_view(p2 - p1) if clearance is not None else "iso"
    cam = camera_for(view)
    # keep only items whose box reaches the region of interest
    near = []
    for it in items:
        m = it.mesh()
        lo, hi = m.bbox
        gap = np.linalg.norm(np.maximum(0, np.maximum(lo - center, center - hi)))
        if gap <= radius_mm * 1.5:
            near.append((it, m))
    focus = set(focus or [])
    c = cam.project(center)
    scale = (size_px / 2 - 40) / radius_mm
    frame = Frame(float(c[0]), float(c[1]), scale, size_px, size_px)
    targets = [p1, p2] if clearance is not None else [center]
    ghosted: set[int] = set()
    # never ghost the focus parts or the parts the points sit on
    involved = {i for i, (it, m) in enumerate(near) if it.name in focus or any(
        np.all(p >= m.bbox[0] - radius_mm * 0.02) and np.all(p <= m.bbox[1] + radius_mm * 0.02)
        for p in targets)}
    for _ in range(3):  # ghost whatever hides the points of interest, then redraw
        layers = []
        for i, (it, m) in enumerate(near):
            if i in ghosted:
                layers.append(Layer(m, an_rgb(CONTEXT_GREY), GHOST_OPACITY, (0.35, 0.37, 0.4),
                                    0.9))
            elif focus and it.name not in focus:
                layers.append(Layer(m, an_rgb(CONTEXT_GREY), 1.0, (0.40, 0.42, 0.45)))
            else:
                layers.append(Layer(m, it.rgb(PALETTE[i % len(PALETTE)]), it.opacity))
        r = render(layers, cam, frame, ssaa=ssaa)
        hiding = set()
        tol = max(radius_mm * 0.02, 4.0 / scale)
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
    elif marker:
        q = frame.to_px(c[:2])
        rr = 18
        d.ellipse([q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr], outline=an.ACCENT, width=3)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            d.line([(q[0] + dx * rr * 0.5, q[1] + dy * rr * 0.5),
                    (q[0] + dx * rr * 1.6, q[1] + dy * rr * 1.6)], fill=an.ACCENT, width=3)
    _decorate(img, r, None, None)
    if caption:
        _tw, th = an.text_size(caption, 20)
        d.rectangle([0, 0, size_px, th + 22], fill=(255, 255, 255))
        d.line([(0, th + 22), (size_px, th + 22)], fill=an.MUTED)
        an.text(d, (size_px / 2, 11), caption, 20, anchor="ma", halo=False)
    result["path"] = _save(img, Path(out_path))
    result["time_s"] = time.perf_counter() - t0
    return {"pictures": [result], "parts_drawn": len(near),
            "ghosted": sorted(near[i][0].name for i in ghosted), "time_s": result["time_s"],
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
