"""Rasteriser and mesh checks against closed-form values."""

import numpy as np
import pytest

from jig.render import samples
from jig.render.mesh import Mesh, tessellate
from jig.render.raster import VIEWS, Camera, Frame, Layer, fit_frame, render


@pytest.fixture(scope="module")
def bracket():
    return samples.bracket()


def box_mesh(x0, y0, z0, x1, y1, z1) -> Mesh:
    import build123d as bd

    b = bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * bd.Box(x1 - x0, y1 - y0, z1 - z0)
    return tessellate(b)


def mesh_volume(m: Mesh) -> float:
    v = m.vertices[m.triangles]
    return float(np.einsum("ij,ij->i", v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6)


def test_bracket_volume_closed_form(bracket):
    # 40x30x5 base + 40x5x25 wall + inside fillet r3 - corner rounds r4 - holes
    base = 40 * 30 * 5 + 40 * 5 * 25
    fillet = (9 - np.pi * 9 / 4) * 40
    rounds = 2 * (16 - np.pi * 16 / 4) * 5
    holes = 2 * np.pi * 2.2**2 * 5 + np.pi * 4**2 * 5
    assert bracket.volume == pytest.approx(base + fillet - rounds - holes, rel=1e-9)


def test_tessellation_is_closed_and_outward(bracket):
    m = tessellate(bracket)
    assert mesh_volume(m) == pytest.approx(bracket.volume, rel=2e-3)
    assert (m.face_ids >= 0).all()


def test_feature_edges_skip_cylinder_seam():
    import build123d as bd

    m = tessellate(bd.Cylinder(5, 10))
    segs = m.feature_edges()
    z = segs[..., 2]
    # only the two end circles: every segment lies at z = -5 or z = +5
    assert np.all(np.isclose(np.abs(z), 5))
    length = np.linalg.norm(segs[:, 1] - segs[:, 0], axis=1).sum()
    assert length == pytest.approx(2 * 2 * np.pi * 5, rel=0.01)


def test_coverage_matches_projected_area():
    m = box_mesh(-10, -5, -2, 10, 5, 2)  # 20 x 10 seen from the top
    cam = VIEWS["top"]
    frame = Frame(0.0, 0.0, 10.0, 400, 300)  # 10 px per mm
    r = render([Layer(m, np.array([0.5, 0.5, 0.5]), edge_color=None)], cam, frame, ssaa=1)
    covered = np.isfinite(r.depth).sum()
    assert covered == pytest.approx(200 * 100, rel=0.01)


def test_nearer_part_wins():
    near = box_mesh(-5, -20, -5, 5, -10, 5)  # in front (smaller y) when looking from the front
    far = box_mesh(-10, 0, -10, 10, 5, 10)
    cam = VIEWS["front"]
    frame = Frame(0.0, 0.0, 10.0, 300, 300)
    layers = [Layer(far, np.array([0.0, 0.0, 1.0]), edge_color=None),
              Layer(near, np.array([1.0, 0.0, 0.0]), edge_color=None)]
    r = render(layers, cam, frame, ssaa=1)
    assert r.owner[150, 150] == 1
    assert r.color[150, 150, 0] > r.color[150, 150, 2]
    assert r.owner[150, 60] == 0  # only the far part reaches out here


def test_inside_out_mesh_shades_the_same():
    m = box_mesh(-5, -5, -5, 5, 5, 5)
    flipped = Mesh(m.vertices, m.triangles[:, [0, 2, 1]], m.face_ids, -m.normals)
    cam = VIEWS["iso"]
    frame = fit_frame(cam.project(m.vertices), 200, 200, 10)
    a = render([Layer(m, np.array([0.8, 0.4, 0.2]), edge_color=None)], cam, frame, ssaa=1)
    b = render([Layer(flipped, np.array([0.8, 0.4, 0.2]), edge_color=None)], cam, frame, ssaa=1)
    assert np.abs(a.color - b.color).max() < 1e-5
    # the three visible faces get three different shades, none black
    covered = a.color[np.isfinite(a.depth)]
    assert covered[:, 0].min() > 0.3
    assert len(np.unique(np.round(covered[:, 0], 2))) >= 3


def test_ghost_blends_over_background():
    m = box_mesh(-5, -5, -5, 5, 5, 5)
    cam = VIEWS["front"]
    frame = Frame(0.0, 0.0, 10.0, 200, 200)
    r = render([Layer(m, np.array([0.0, 0.0, 0.0]), 0.25, edge_color=None)], cam, frame, ssaa=1)
    # 25% of a dark shade over white stays light
    assert r.color[100, 100].min() > 0.6


def test_clip_plane_removes_half():
    m = box_mesh(-10, -10, -10, 10, 10, 10)
    cam = VIEWS["top"]
    frame = Frame(0.0, 0.0, 10.0, 300, 300)
    r = render([Layer(m, np.array([0.5, 0.5, 0.5]), edge_color=None)], cam, frame, ssaa=1,
               clip=((0, 0, 0), (1, 0, 0)), back_color=(0, 0, 0))
    covered = np.isfinite(r.depth)
    assert covered[:, :150].sum() == pytest.approx(200 * 100, rel=0.02)
    assert covered[:, 160:].sum() == 0


def test_edges_drawn_dark_on_light_part(bracket):
    m = tessellate(bracket)
    cam = VIEWS["iso"]
    frame = fit_frame(cam.project(m.vertices), 512, 512, 20)
    r = render([Layer(m, np.array([0.9, 0.9, 0.9]))], cam, frame)
    assert r.ink.sum() > 2000
    assert r.color[r.ink].mean() < 0.6


def test_camera_axes():
    c = Camera(np.array([0.0, 1.0, 0.0]))  # front
    assert np.allclose(c.right, [1, 0, 0]) and np.allclose(c.up, [0, 0, 1])
    t = VIEWS["top"]
    assert np.allclose(t.right, [1, 0, 0]) and np.allclose(t.up, [0, 1, 0])
    r = VIEWS["right"]
    assert np.allclose(r.right, [0, 1, 0]) and np.allclose(r.up, [0, 0, 1])
