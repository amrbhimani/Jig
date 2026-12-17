"""Lighter picture meshes (jig.render.lod): simplification, the files prepare writes, choosing a
level by on-screen size, and not drawing the back faces of closed parts."""

import json
import shutil

import numpy as np
from PIL import Image

from jig.render import lod, render_snapshot
from jig.render.mesh import Mesh, simplify
from jig.render.raster import VIEWS, Layer, fit_frame, render


def sphere(n=64, r=10.0):
    """A closed UV sphere with outward triangles (about 2 n^2 triangles)."""
    th = np.linspace(0, np.pi, n + 1)[1:-1]
    ph = np.linspace(0, 2 * np.pi, 2 * n, endpoint=False)
    t, p = np.meshgrid(th, ph, indexing="ij")
    ring = np.stack([np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)], -1).reshape(-1, 3)
    v = np.vstack([[0, 0, 1], ring, [0, 0, -1]]) * r
    m = 2 * n
    tris = []
    for j in range(m):
        tris.append([0, 1 + j, 1 + (j + 1) % m])
    for i in range(n - 2):
        for j in range(m):
            a, b = 1 + i * m + j, 1 + i * m + (j + 1) % m
            c, d = a + m, b + m
            tris += [[a, c, b], [b, c, d]]
    last = len(v) - 1
    base = 1 + (n - 2) * m
    for j in range(m):
        tris.append([base + j, last, base + (j + 1) % m])
    return Mesh(v, np.array(tris))


def box(lo=(0, 0, 0), hi=(10, 6, 4)):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    c = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
    v = lo + c * (hi - lo)
    t = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1],
                  [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    return Mesh(v, t)


def test_simplify_reduces_and_keeps_shape():
    s = sphere(96)
    out = simplify(s, 1.0)
    assert len(out.triangles) < len(s.triangles) / 4
    r = np.linalg.norm(out.vertices, axis=1)
    assert np.all(np.abs(r - 10) < 1.0)  # every vertex within a cell of the surface
    assert lod.is_closed(out)  # still a closed surface
    assert np.allclose(np.linalg.norm(out.normals, axis=1), 1, atol=1e-6)


def test_simplify_keeps_sharp_edges_of_a_box():
    b = box()
    out = simplify(b, 0.5)  # cells much smaller than the box: nothing to merge
    assert len(out.triangles) == 12
    e = out.feature_edges()
    assert len(e) == 12  # the 12 box edges, none of the face diagonals


def test_is_closed():
    assert lod.is_closed(box())
    assert lod.is_closed(sphere(16))
    open_box = Mesh(box().vertices, box().triangles[:-2])
    assert not lod.is_closed(open_box)
    inside_out = Mesh(box().vertices, box().triangles[:, [0, 2, 1]])
    assert not lod.is_closed(inside_out)


def test_back_faces_of_closed_parts_are_skipped_without_changing_the_picture():
    s = sphere(32)
    cam = VIEWS["iso"]
    frame = fit_frame(cam.project(s.vertices), 256, 256, 10)
    a = render([Layer(s, np.array([0.8, 0.4, 0.2]))], cam, frame, ssaa=2)
    b = render([Layer(s, np.array([0.8, 0.4, 0.2]), cull_back=True)], cam, frame, ssaa=2)
    assert np.array_equal(a.color, b.color)


def test_prepare_writes_picture_meshes_that_load(bench):
    root = bench.root
    idx = json.loads((root / lod.INDEX).read_text(encoding="utf-8"))
    assert idx["format"] == lod.FORMAT and len(idx["levels_mm"]) == len(lod.LEVEL_DIVISORS)
    pm = lod.PictureMeshes(bench)
    assert pm.available
    cid = next(iter(idx["components"]))
    full_tris = bench.components[cid].geometry.mesh.triangle_count
    for k in range(len(lod.LEVEL_DIVISORS)):
        m = pm.mesh(cid, k)
        assert 0 < len(m.triangles) <= full_tris
        assert len(m.normals) == len(m.vertices)
    assert pm.level_for(None) is None
    assert pm.level_for(pm.levels_mm[0] / 2) is None  # finer than every level: the full mesh
    assert pm.level_for(pm.levels_mm[-1] * 10) == len(pm.levels_mm) - 1


def test_stale_picture_meshes_are_not_used(bench, tmp_path):
    root = tmp_path / "snap"
    shutil.copytree(bench.root, root)
    p = root / lod.INDEX
    idx = json.loads(p.read_text(encoding="utf-8"))
    idx["coarse_triangles"] += 1  # as if the coarse meshes had been rewritten since
    p.write_text(json.dumps(idx), encoding="utf-8")
    from jig.snapshot.loader import load

    assert not lod.PictureMeshes(load(root)).available


def test_whole_robot_views_use_lighter_meshes_and_look_the_same(bench, tmp_path):
    from jig.snapshot.loader import load

    plain = tmp_path / "plain"
    shutil.copytree(bench.root, plain)
    for f in (lod.INDEX, lod.VERTICES, lod.NORMALS, lod.TRIANGLES, lod.EDGES, lod.HULLS):
        (plain / f).unlink()
    a = render_snapshot(load(plain), tmp_path / "a", views=("iso", "front", "top"), sheet=False)
    b = render_snapshot(bench, tmp_path / "b", views=("iso", "front", "top"), sheet=False)
    assert a["triangles"] == b["triangles"]  # reports the robot's coarse mesh either way
    for pa, pb in zip(a["pictures"], b["pictures"], strict=True):
        if pa.get("kind") != "view":
            continue
        ia = np.asarray(Image.open(pa["path"]).convert("L"), float)
        ib = np.asarray(Image.open(pb["path"]).convert("L"), float)
        assert ia.shape == ib.shape
        assert np.mean(np.abs(ia - ib) > 60) < 0.03, pa["view"]  # same picture, edges moved a little


def test_frames_come_from_hull_points_with_the_full_meshes_extremes(bench):
    from jig.render import snapshot_items
    from jig.render.views import camera_for

    items, _info = snapshot_items(bench)
    with_hull = [it for it in items if it.geom.hull() is not None]
    assert with_hull
    for v in ("iso", "front", "top"):
        cam = camera_for(v)
        a = fit_frame(np.concatenate([cam.project(it.mesh().vertices) for it in with_hull]), 512, 512, 20)
        b = fit_frame(np.concatenate([cam.project(it.fit_points()) for it in with_hull]), 512, 512, 20)
        assert np.allclose([a.cx, a.cy, a.scale], [b.cx, b.cy, b.scale], rtol=1e-6, atol=1e-6)
