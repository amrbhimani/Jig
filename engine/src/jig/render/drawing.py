"""Labelled line drawings: exact hidden-line views from OpenCascade, with hole labels
(H1, H2, ...), named features the caller passes in, and overall dimensions. PNG and SVG."""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
from PIL import Image, ImageDraw

from jig.core import JigError
from jig.render import annotate as an
from jig.render.items import as_items
from jig.render.labels import hole_patterns, id_ranges
from jig.render.raster import VIEWS, Camera, Frame, Layer, render, unit

ORTHO = ("front", "top", "right", "left", "back", "bottom")
# third-angle layout: top above front, right beside front, iso in the free corner
LAYOUT = {"top": (0, 0), "iso": (1, 0), "front": (0, 1), "right": (1, 1)}


def find_holes(shape) -> list[dict]:
    """Round holes: concave full cylinders, coaxial pieces merged. Sorted by x, then y,
    then z of their centre, and numbered H1, H2, ... in that order."""
    import build123d as bd

    groups: list[dict] = []
    for f in shape.faces():
        if f.geom_type != bd.GeomType.CYLINDER:
            continue
        ax = f.axis_of_rotation
        a0 = np.array(tuple(ax.position))
        ad = unit(np.array(tuple(ax.direction)))
        p = np.array(tuple(f.position_at(0.5, 0.5)))
        n = np.array(tuple(f.normal_at(f.position_at(0.5, 0.5))))
        radial = (p - a0) - ((p - a0) @ ad) * ad
        if radial @ n >= 0:  # convex: a boss or rounded corner, not a hole
            continue
        r = float(f.radius)
        bb = f.bounding_box()
        pts = np.array([tuple(bb.min), tuple(bb.max)])
        for g in groups:
            same_axis = abs(abs(g["axis"] @ ad) - 1) < 1e-6
            off = (a0 - g["origin"]) - ((a0 - g["origin"]) @ g["axis"]) * g["axis"]
            if same_axis and np.linalg.norm(off) < 1e-6 and abs(g["radius_mm"] - r) < 1e-6:
                g["area"] += f.area
                g["pts"].append(pts)
                g["faces"].append(f)
                break
        else:
            groups.append({"origin": a0, "axis": ad, "radius_mm": r, "area": f.area,
                           "pts": [pts], "faces": [f]})
    holes = []
    for g in groups:
        ad, a0 = g["axis"], g["origin"]
        ts = []
        for f in g["faces"]:
            for v in f.vertices():
                ts.append((np.array(tuple(v)) - a0) @ ad)
            for e in f.edges():
                for t in (0.0, 0.5, 1.0):
                    ts.append((np.array(tuple(e.position_at(t))) - a0) @ ad)
        t0, t1 = min(ts), max(ts)
        length = t1 - t0
        if length <= 1e-9 or g["area"] < 0.95 * 2 * np.pi * g["radius_mm"] * length:
            continue  # partial cylinder (a fillet or slot end), not a round hole
        holes.append({"diameter_mm": 2 * g["radius_mm"], "depth_mm": length,
                      "axis": ad.tolist(), "ends_mm": [(a0 + ad * t0).tolist(),
                                                       (a0 + ad * t1).tolist()],
                      "center_mm": (a0 + ad * (t0 + t1) / 2).tolist()})
    return _number(holes)


def _number(holes: list[dict]) -> list[dict]:
    holes.sort(key=lambda h: tuple(round(c, 3) for c in h["center_mm"]))
    for i, h in enumerate(holes):
        h["id"] = f"H{i + 1}"
    return holes


@dataclass
class _Svg:
    w: int
    h: int
    parts: list[str] = field(default_factory=list)

    def polyline(self, pts, stroke, width, dash=None):
        d = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<polyline points="{d}" fill="none" stroke="{stroke}" '
                          f'stroke-width="{width}"{da} stroke-linecap="round"/>')

    def text(self, x, y, s, size, fill="#1c1f24", anchor="middle"):
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" '
                          f'font-family="sans-serif" fill="{fill}" text-anchor="{anchor}" '
                          f'dominant-baseline="central">{escape(s)}</text>')

    def rect(self, box, stroke, fill="#ffffff"):
        x0, y0, x1, y1 = box
        self.parts.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" '
                          f'height="{y1 - y0:.1f}" rx="4" fill="{fill}" stroke="{stroke}" '
                          f'stroke-width="2"/>')

    def circle(self, x, y, r, fill):
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}"/>')

    def write(self, path: Path) -> str:
        body = "\n".join(self.parts)
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" '
                        f'height="{self.h}" viewBox="0 0 {self.w} {self.h}">\n'
                        f'<rect width="100%" height="100%" fill="#ffffff"/>\n{body}\n</svg>\n', encoding="utf-8")
        return str(path)


def _hex(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*tuple(int(c) for c in rgb))


def _polylines(edges, scale_px_per_mm: float) -> list[np.ndarray]:
    import build123d as bd

    out = []
    for e in edges:
        if e.geom_type == bd.GeomType.LINE:
            ts = [0.0, 1.0]
        else:
            n = int(np.clip(np.ceil(e.length * scale_px_per_mm / 3), 8, 400))
            ts = np.linspace(0, 1, n)
        out.append(np.array([tuple(e.position_at(t))[:2] for t in ts]))
    return out


def line_drawing(items, out_dir, *, name: str = "part", views=("top", "iso", "front", "right"),
                 labels=None, holes=True, dimensions: bool = True, svg: bool = True,
                 size_px: int = 1024, hidden: bool = True) -> dict:
    """Hidden-line views on one sheet, with labels the user can point at.

    labels: list of {"name": str, "point": [x, y, z]} or {"name": str, "face": Face}
        (optionally "normal": [x, y, z]) for named faces and features.
    holes: True to find round holes and label them H1, H2, ...; a list of hole dicts
        (id, center_mm, axis, diameter_mm, ends_mm) to use someone else's numbering; or False.
    """
    import build123d as bd

    t0 = time.perf_counter()
    items = as_items(items)
    shapes = []
    for it in items:
        if it.shape is None:
            raise JigError("needs_exact_geometry", "line drawings need exact shapes "
                           "(.brep/.step or a build123d shape), not meshes", item=it.name)
        shapes.append(it.shape)
    shape = shapes[0] if len(shapes) == 1 else bd.Compound(shapes)
    bb = shape.bounding_box()
    lo, hi = np.array(tuple(bb.min)), np.array(tuple(bb.max))
    size = hi - lo
    center = (lo + hi) / 2
    if holes is True:  # per part, so coaxial holes in different parts stay apart
        hole_list = []
        for it, s in zip(items, shapes):
            hole_list += [dict(h, part=it.name) for h in find_holes(s)]
        _number(hole_list)
    else:
        hole_list = list(holes) if holes else []
    feats = []
    for lab in labels or []:
        if "point" in lab:
            p = np.asarray(lab["point"], dtype=np.float64)
            nrm = np.asarray(lab["normal"], dtype=np.float64) if "normal" in lab else None
        elif "face" in lab:
            f = lab["face"]
            p = np.array(tuple(f.position_at(0.5, 0.5)))
            nrm = np.array(tuple(f.normal_at(f.position_at(0.5, 0.5))))
        else:
            raise JigError("bad_label", "a label needs a point or a face", label=lab.get("name"))
        feats.append({"name": str(lab["name"]), "point": p, "normal": nrm})
    meshes = [it.mesh() for it in items]

    views = list(views)
    single = len(views) == 1
    cols = 1 if single else 2
    rows = 1 if single else (len(views) + 1) // 2
    cell_w = size_px // cols
    cell_h = size_px // cols
    cap = 30
    W, H = cell_w * cols, (cell_h + cap) * rows
    k = 2  # draw lines at 2x and filter down for smooth edges
    hi_img = Image.new("RGB", (W * k, H * k), (255, 255, 255))
    hd = ImageDraw.Draw(hi_img)
    svg_doc = _Svg(W, H)
    ink_rgb, hid_rgb = (28, 31, 36), (150, 156, 166)

    cams = {v: VIEWS[v] if isinstance(v, str) else Camera(np.asarray(v, float)) for v in views}
    margin = 70 if dimensions else 34
    scales = {}
    for v, cam in cams.items():
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                            for z in (lo[2], hi[2])])
        c = cam.project(corners)
        span = np.maximum(c.max(axis=0) - c.min(axis=0), 1e-6)
        scales[v] = min((cell_w - 2 * margin) / span[0], (cell_h - 2 * margin) / span[1])
    ortho_s = [scales[v] for v in views if v in ORTHO]
    if ortho_s:
        for v in views:
            if v in ORTHO:
                scales[v] = min(ortho_s)
    order = views
    origins, frames, cam_info = {}, {}, {}
    for i, v in enumerate(order):
        col, row = (LAYOUT[v] if (v in LAYOUT and not single and len(views) == 4)
                    else (i % cols, i // cols))
        ox, oy = col * cell_w, row * (cell_h + cap) + cap
        origins[v] = (ox, oy)
        cam = cams[v]
        cc = cam.project(center)
        frames[v] = Frame(float(cc[0]), float(cc[1]), scales[v], cell_w, cell_h)
        t1 = time.perf_counter()
        vis, hid = shape.drawing_view(tuple(center - cam.direction * (size.max() * 4 + 100)),
                                      tuple(cam.up), tuple(center))
        cam_info[v] = {"hlr_s": time.perf_counter() - t1, "visible_edges": len(vis),
                       "hidden_edges": len(hid)}
        fr = frames[v]
        for edges, rgb, width, dash in ((hid if hidden else [], hid_rgb, 1, "4,3"),
                                        (vis, ink_rgb, 2, None)):
            for pl in _polylines(edges, fr.scale):
                px = fr.to_px(pl + cc[:2]) + np.array([ox, oy])
                if dash:
                    _dash_poly(hd, px * k, rgb, width * k, 7 * k, 4 * k)
                else:
                    hd.line([tuple(p) for p in px * k], fill=rgb, width=width * k, joint="curve")
                svg_doc.polyline(px, _hex(rgb), width, dash)
    img = hi_img.resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    def px_fn(v):
        ox, oy = origins[v]
        fr, cam = frames[v], cams[v]
        return lambda p: fr.to_px(cam.project(p)[:2]) + np.array([ox, oy])

    for v in order:  # captions, frames and dimensions first, so labels can avoid them
        ox, oy = origins[v]
        cap_txt = v.capitalize() if isinstance(v, str) else "View"
        an.text(d, (ox + cell_w / 2, oy - cap / 2), cap_txt, 18, anchor="mm", halo=False)
        svg_doc.text(ox + cell_w / 2, oy - cap / 2, cap_txt, 18)
        if ox > 0:
            d.line([(ox, oy - cap), (ox, oy + cell_h)], fill=(220, 223, 228))
        if oy - cap > 0:
            d.line([(ox, oy - cap), (ox + cell_w, oy - cap)], fill=(220, 223, 228))
        if dimensions and v in ("front", "right", "top"):
            _overall_dims(d, svg_doc, v, lo, hi, cams[v], px_fn(v), len(views) == 4)
    gray = np.asarray(img.convert("L"))
    placer = an.LabelPlacer(gray < 235)
    label_count = 0
    groups = hole_patterns(hole_list)
    ortho_views = [v for v in order if v in ORTHO]

    def home(axis) -> str | None:
        """The flat view on the sheet that shows a hole face-on (axis towards the camera)."""
        ax = np.asarray(axis, float)
        best = max(ortho_views, key=lambda v: abs(ax @ cams[v].direction), default=None)
        return best if best is not None and abs(ax @ cams[best].direction) >= 0.9 else None

    # per view: visibility of anchors from a quick depth picture (exact enough at this scale)
    ctx_views = {}
    for v in order:
        ox, oy = origins[v]
        fr, cam = frames[v], cams[v]
        r = render([Layer(m, np.array([0.5, 0.5, 0.5]), edge_color=None) for m in meshes], cam,
                   fr, ssaa=1)
        ctx_views[v] = (r, max(3.0 / fr.scale, size.max() * 2e-3))

    def to_px(v, p):
        ox, oy = origins[v]
        return frames[v].to_px(cams[v].project(p)[:2]) + np.array([ox, oy])

    def visible(v, p):
        r, tol = ctx_views[v]
        fr = frames[v]
        q = cams[v].project(p)
        x, y = (int(c) for c in fr.to_px(q[:2]))
        if not (0 <= x < fr.width and 0 <= y < fr.height):
            return False
        return bool(r.depth[max(y - 1, 0):y + 2, max(x - 1, 0):x + 2].max() >= q[2] - tol)

    def bounds(v):
        ox, oy = origins[v]
        return (ox, oy, ox + cell_w, oy + cell_h)

    def anchor_of(v, hole):
        ends = [np.asarray(e, float) for e in hole.get("ends_mm", [hole["center_mm"]])]
        ends.sort(key=lambda e: cams[v].project(e)[2])
        a = next((e for e in ends if visible(v, e)), None)
        return (a if a is not None else ends[0]), a is not None

    # 1) small ids printed at each hole of a pattern, in the view that shows it face-on
    small = 11
    for g in groups:
        hv = home(g["axis"])
        if g["kind"] == "single" or hv is None:
            continue
        for hole in g["holes"]:
            p, _shown = anchor_of(hv, hole)
            q = to_px(hv, p)
            tw, th = an.text_size(hole["id"], small)
            rad = hole["diameter_mm"] / 2 * frames[hv].scale
            if rad * 2 >= tw + 2:  # fits inside the hole
                c = q
            else:
                c = q + np.array([rad + tw / 2 + 2, -(rad + th / 2 + 1)])
            box = (c[0] - tw / 2 - 1, c[1] - th / 2 - 1, c[0] + tw / 2 + 1, c[1] + th / 2 + 1)
            placer.reserve(box)
            an.text(d, tuple(c), hole["id"], small, an.ACCENT, anchor="mm")
            svg_doc.text(c[0], c[1], hole["id"], small, _hex(an.ACCENT))
    # 2) one full callout per hole or pattern in its face-on view; the iso view (or a sheet
    #    with no face-on view for it) gets one short callout per hole or pattern
    for g in groups:
        hv = home(g["axis"])
        targets = []
        if hv is not None:
            targets.append((hv, g["text"]))
        for v in order:
            if v == hv:
                continue
            if v not in ORTHO:
                short = g["text"] if hv is None else (
                    g["ids"][0] if g["kind"] == "single" else id_ranges(g["ids"]))
                targets.append((v, short))
            elif hv is None and v == order[-1] and not any(u not in ORTHO for u in order):
                targets.append((v, g["text"]))  # no iso and no face-on view: label it once
        for v, txt in targets:
            cands = [anchor_of(v, h) for h in g["holes"]]
            pts = [to_px(v, p) for p, _ in cands]
            ox, oy = origins[v]
            mid = np.array([ox + cell_w / 2, oy + cell_h / 2])
            if v == hv and g["kind"] != "single":
                # a dashed frame round the pattern; the callout points at the frame side
                # nearest the edge of the view, so it covers none of the small ids
                rad = g["diameter_mm"] / 2 * frames[v].scale
                pa = np.array(pts)
                lo_px, hi_px = pa.min(axis=0) - rad - 12, pa.max(axis=0) + rad + 12
                rect = [(lo_px[0], lo_px[1]), (hi_px[0], lo_px[1]), (hi_px[0], hi_px[1]),
                        (lo_px[0], hi_px[1]), (lo_px[0], lo_px[1])]
                _dash_poly(d, rect, an.ACCENT, 1, 5, 4)
                svg_doc.polyline(rect, _hex(an.ACCENT), 1, "5,4")
                sides = [np.array([(lo_px[0] + hi_px[0]) / 2, lo_px[1]]),
                         np.array([(lo_px[0] + hi_px[0]) / 2, hi_px[1]]),
                         np.array([lo_px[0], (lo_px[1] + hi_px[1]) / 2]),
                         np.array([hi_px[0], (lo_px[1] + hi_px[1]) / 2])]
                b = bounds(v)
                room = [q[1] - b[1], b[3] - q[1], q[0] - b[0], b[2] - q[0]]
                anchor, shown = sides[int(np.argmin(room))], True
            else:
                # the hole of the group nearest the outside of the view
                k = int(np.argmax([np.linalg.norm(q - mid) for q in pts])) if len(pts) > 1 else 0
                anchor, shown = pts[k], cands[k][1]
            _callout(d, svg_doc, placer, anchor, txt, an.ACCENT, dashed=not shown,
                     bounds=bounds(v))
            label_count += 1
    for v in order:
        cam = cams[v]
        is_iso = v not in ORTHO
        for f in feats:
            shown = visible(v, f["point"])
            if f["normal"] is not None and not is_iso:
                shown = shown and (-(unit(f["normal"]) @ cam.direction)) > 0.3
            if not shown and not (is_iso and f["normal"] is None):
                continue
            _callout(d, svg_doc, placer, to_px(v, f["point"]), f["name"], (40, 90, 200),
                     dashed=not shown, bounds=bounds(v))
            label_count += 1
    if dimensions:
        an.text(d, (W - 12, H - 10), "Overall " + " x ".join(f"{s:.1f}" for s in size) + " mm",
                15, an.MUTED, anchor="rb")
        svg_doc.text(W - 12, H - 16, "Overall " + " x ".join(f"{s:.1f}" for s in size) + " mm",
                     15, "#606670", anchor="end")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    png = out / f"{name}_drawing.png"
    img.save(png, compress_level=3)
    result = {"pictures": [{"kind": "drawing", "views": [str(v) for v in views],
                            "path": str(png), "time_s": time.perf_counter() - t0}],
              "holes": [{k: h[k] for k in ("id", "part", "diameter_mm", "center_mm") if k in h}
                        for h in hole_list],
              "hole_groups": [{"ids": g["ids"], "text": g["text"]} for g in groups],
              "labels": label_count, "size_mm": size.tolist(),
              "hlr_s": sum(c["hlr_s"] for c in cam_info.values())}
    if svg:
        result["pictures"][0]["svg"] = svg_doc.write(out / f"{name}_drawing.svg")
    result["time_s"] = time.perf_counter() - t0
    return result


def _dash_poly(draw, pts, rgb, width, dash, gap):
    pts = np.asarray(pts, float)
    carry = 0.0
    on = True
    for a, b in itertools.pairwise(pts):
        seg = np.linalg.norm(b - a)
        if seg < 1e-9:
            continue
        dvec = (b - a) / seg
        s = 0.0
        while s < seg:
            left = (dash if on else gap) - carry
            e = min(s + left, seg)
            if on:
                draw.line([tuple(a + dvec * s), tuple(a + dvec * e)], fill=rgb, width=int(width))
            if e - s >= left - 1e-9:
                on, carry = not on, 0.0
            else:
                carry += e - s
            s = e


def _callout(d, svg_doc, placer, anchor, txt, rgb, dashed=False, bounds=None):
    an.callout(d, placer, anchor, txt, 15, rgb, dashed, bounds=bounds)
    box = placer.boxes[-1]
    ex = float(np.clip(anchor[0], box[0], box[2]))
    ey = float(np.clip(anchor[1], box[1], box[3]))
    col = _hex(rgb)
    svg_doc.polyline([anchor, (ex, ey)], col, 2, "6,4" if dashed else None)
    svg_doc.circle(anchor[0], anchor[1], 3.5, col)
    svg_doc.rect(box, col)
    svg_doc.text((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, txt, 15, col)


def _overall_dims(d, svg_doc, view, lo, hi, cam, to_px, full_sheet):
    """Overall size, each dimension once on a 4-view sheet: width and height on the front
    view, depth on the right view (on a single view, both of its directions)."""
    pairs = {"front": [(0, "below"), (2, "left")], "right": [(1, "below"), (2, "left")],
             "top": [(0, "above"), (1, "left")]}[view]
    if full_sheet:
        pairs = {"front": pairs, "right": [(1, "below")], "top": []}[view]
    for axis, where in pairs:
        a = lo.copy()
        b = lo.copy()
        b[axis] = hi[axis]
        pa, pb = to_px(a), to_px(b)
        corners = np.array([to_px(np.array([x, y, z])) for x in (lo[0], hi[0])
                            for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        if where in ("below", "above"):
            y = corners[:, 1].max() + 28 if where == "below" else corners[:, 1].min() - 28
            p1 = np.array([min(pa[0], pb[0]), y])
            p2 = np.array([max(pa[0], pb[0]), y])
        else:
            x = corners[:, 0].min() - 34
            p1 = np.array([x, max(pa[1], pb[1])])
            p2 = np.array([x, min(pa[1], pb[1])])
        if np.linalg.norm(p2 - p1) < 8:
            continue
        lab = f"{hi[axis] - lo[axis]:.1f}"
        an.dimension(d, p1, p2, lab, 0, size=15)
        svg_doc.polyline([p1, p2], "#1c1f24", 1.5)
        m = (p1 + p2) / 2
        svg_doc.text(m[0], m[1] - 10, lab, 15)
