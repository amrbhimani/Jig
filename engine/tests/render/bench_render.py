"""Rendering benchmark behind docs/decisions/002-rendering.md (not collected by pytest).

    uv run python tests/render/bench_render.py [out_dir] [--robot-only]

Prints one JSON document. Times exclude the kernel import, which is reported on its own.
Approach B (painter's algorithm with Pillow polygons) is kept here only for comparison.
"""

from __future__ import annotations

import json
import resource
import sys
import tempfile
import time
from pathlib import Path

t_start = time.perf_counter()
import build123d

KERNEL_IMPORT_S = time.perf_counter() - t_start

import numpy as np
from PIL import Image, ImageDraw

from jig.render import (
    before_after,
    closeup,
    line_drawing,
    samples,
    scene_view,
    section_view,
    standard_views,
)
from jig.render.mesh import tessellate, triangle_normals
from jig.render.raster import LIGHT, VIEWS, Layer, fit_frame, render


def rss_mb() -> float:
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / 1e6 if sys.platform == "darwin" else r / 1e3


def painter(mesh, cam, size, ssaa, rgb):
    """Approach B: sort triangles far to near, fill with Pillow, edges in the same order."""
    fr = fit_frame(cam.project(mesh.vertices), size, size, 40).scaled(ssaa)
    c = cam.project(mesh.vertices)
    p = fr.to_px(c[:, :2])
    tn = triangle_normals(mesh.vertices, mesh.triangles) @ cam.basis.T
    tn[tn[:, 2] > 0] *= -1
    lum = 0.32 + 0.58 * np.clip(tn @ LIGHT, 0, None)
    depth = c[mesh.triangles, 2].mean(axis=1)
    im = Image.new("RGB", (fr.width, fr.height), "white")
    dr = ImageDraw.Draw(im)
    cols = (np.clip(lum[:, None] * rgb, 0, 1) * 255).astype(int)
    e = cam.project(mesh.feature_edges())
    ep = fr.to_px(e[..., :2])
    items = [(depth[i], 0, i) for i in range(len(depth))]
    items += [(e[k, :, 2].mean() - 1e-3, 1, k) for k in range(len(e))]
    items.sort(key=lambda t: -t[0])
    for _, kind, i in items:
        if kind == 0:
            dr.polygon([tuple(p[j]) for j in mesh.triangles[i]], fill=tuple(cols[i]),
                       outline=tuple(cols[i]))
        else:
            dr.line([tuple(ep[i, 0]), tuple(ep[i, 1])], fill=(30, 33, 38), width=2 * ssaa)
    return im.resize((size, size), Image.BOX) if ssaa > 1 else im


def timed(fn, *a, **k):
    t = time.perf_counter()
    r = fn(*a, **k)
    return r, time.perf_counter() - t


def trial(out: Path) -> dict:
    """Approach A (z-buffer) against B (painter's) on the bracket and the robot stand-in."""
    res = {}
    rgb = np.array([0.85, 0.33, 0.31])
    br = tessellate(samples.bracket())
    robot = samples.robot_stress()
    robot_layers = [Layer(it["mesh"].transformed(it["placement"]), rgb) for it in robot]
    rmesh_v = np.concatenate([ly.mesh.vertices for ly in robot_layers])
    from jig.render.mesh import Mesh

    off = np.cumsum([0] + [len(ly.mesh.vertices) for ly in robot_layers[:-1]])
    rmesh = Mesh(rmesh_v, np.concatenate([ly.mesh.triangles + o
                                          for ly, o in zip(robot_layers, off)]))
    for case, layers, mesh in (("bracket", [Layer(br, rgb)], br),
                               ("robot_1000", robot_layers, rmesh)):
        for ssaa in (1, 2):
            t = 0.0
            for v in ("front", "top", "right"):
                cam = VIEWS[v]
                fr = fit_frame(cam.project(mesh.vertices), 1024, 1024, 40)
                r, dt = timed(render, layers, cam, fr, ssaa=ssaa)
                t += dt
                if v == "front":
                    Image.fromarray((r.color * 255).astype(np.uint8)).save(
                        out / f"trial_A{ssaa}_{case}.png")
            res[f"A_zbuffer_ssaa{ssaa}_{case}_three_views_s"] = t
            t = 0.0
            for v in ("front", "top", "right"):
                im, dt = timed(painter, mesh, VIEWS[v], 1024, ssaa, rgb)
                t += dt
                if v == "front":
                    im.save(out / f"trial_B{ssaa}_{case}.png")
            res[f"B_painter_ssaa{ssaa}_{case}_three_views_s"] = t
    return res


def pictures(out: Path) -> dict:
    res = {}
    br = samples.bracket()
    asm = samples.assembly()
    _, dt = timed(standard_views, br, out, views=("front", "top", "right"), sheet=False,
                  name="bracket3")
    res["bracket_three_views_s"] = dt
    _, dt = timed(standard_views, br, out, name="bracket")
    res["bracket_four_views_and_sheet_s"] = dt
    focus = [a for a in asm if a["name"] == "Bracket"]
    ctx = [a for a in asm if a["name"] != "Bracket"]
    res["scene_view_s"] = timed(scene_view, focus, ctx, out / "scene.png")[1]
    res["closeup_s"] = timed(closeup, asm, (4, 20, 34), 14, out / "closeup.png",
                             focus=["Pulley", "Motor"], clearance=samples.PULLEY_MOTOR_GAP,
                             caption="Pulley to motor: tightest clearance")[1]
    top = next(f for f in br.faces() if abs(f.center().Z - 30) < 1e-6)
    r, dt = timed(line_drawing, br, out, name="bracket",
                  labels=[{"name": "Wall.top", "face": top}])
    res["line_drawing_s"] = dt
    res["line_drawing_hlr_s"] = r["hlr_s"]
    res["section_s"] = timed(section_view, br, out / "section.png", (0, 0, 0), (1, 0, 0))[1]
    after = br - build123d.Pos(0, 12.5, 20) * build123d.Rot(90, 0, 0) * build123d.Cylinder(7, 5)
    res["before_after_s"] = timed(before_after, br, after, out / "before_after.png")[1]
    asm_drawing = timed(line_drawing, asm, out, name="assembly")[1]
    res["assembly_line_drawing_s"] = asm_drawing
    return res


def robot(out: Path) -> dict:
    res = {"rss_after_kernel_import_mb": rss_mb()}
    items, dt = timed(samples.robot_stress)
    res["robot_build_and_mesh_s"] = dt
    res["robot_triangles"] = int(sum(len(i["mesh"].triangles) for i in items))
    _, dt = timed(standard_views, items, out, name="robot")
    res["robot_four_views_and_sheet_s"] = dt
    _, dt = timed(standard_views, items, out, views=("front", "top", "right"), sheet=False,
                  name="robot3")
    res["robot_three_views_s"] = dt
    focus = items[:3]
    _r, dt = timed(scene_view, focus, items[3:], out / "robot_scene.png")
    res["robot_scene_view_s"] = dt
    res["peak_rss_mb"] = rss_mb()
    return res


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = Path(args[0]) if args else Path(tempfile.mkdtemp(prefix="jig-bench-"))
    out.mkdir(parents=True, exist_ok=True)
    result = {"kernel_import_s": KERNEL_IMPORT_S, "out": str(out)}
    if "--robot-only" in sys.argv:
        result.update(robot(out))
    else:
        result.update(pictures(out))
        result.update(trial(out))
    print(json.dumps({k: round(v, 3) if isinstance(v, float) else v
                      for k, v in result.items()}, indent=1))
