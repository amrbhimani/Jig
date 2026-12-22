"""Prepare takes an STL part's coarse mesh and box straight from its triangles: the same triangles,
winding and box that meshing the polyhedral solid gives, without the kernel work (minutes on a
part of a few hundred thousand triangles)."""

from pathlib import Path

import numpy as np

from jig.snapshot import geometry as geo


def write_stl(path: Path, tri: np.ndarray) -> None:
    rec = np.zeros(len(tri), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["v"] = tri
    path.write_bytes(b"\0" * 80 + np.uint32(len(tri)).tobytes() + rec.tobytes())


def sphere_tris(n=12, r=7.0, centre=(1.0, 2.0, 3.0)):
    th = np.linspace(0, np.pi, n + 1)
    ph = np.linspace(0, 2 * np.pi, 2 * n + 1)
    p = lambda i, j: np.array([np.sin(th[i]) * np.cos(ph[j]), np.sin(th[i]) * np.sin(ph[j]), np.cos(th[i])]) * r + centre
    out = []
    for i in range(n):
        for j in range(2 * n):
            a, b, c, d = p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)
            if i > 0:
                out.append([a, b, d])
            if i < n - 1:
                out.append([b, c, d])
    return np.array(out, np.float32)


def canon(c):
    """Triangles as rows, each rotated to start at its smallest corner (keeps the winding), sorted."""
    c = np.asarray(c, np.float64)
    key = c[:, :, 0] * 1e12 + c[:, :, 1] * 1e6 + c[:, :, 2]
    idx = (np.argmin(key, axis=1)[:, None] + np.arange(3)) % 3
    r = np.take_along_axis(c, idx[:, :, None], axis=1).reshape(-1, 9)
    return r[np.lexsort(r.T[::-1])]


def test_stl_mesh_is_the_kernel_mesh_of_the_solid(tmp_path):
    out = sphere_tris()
    inside_out = sphere_tris(centre=(30.0, 0.0, 0.0))[:, [0, 2, 1]]  # read_stl_solid reverses it
    write_stl(tmp_path / "a.stl", out)
    write_stl(tmp_path / "b.stl", inside_out)
    files = [tmp_path / "a.stl", tmp_path / "b.stl"]
    shape = geo.read_stl_solids(files)
    kv, kt = geo.mesh(shape, 0.5, 30)
    v, t = geo.stl_mesh(files)
    assert v.dtype == np.float32 and t.dtype == np.uint32 and len(t) == len(kt)
    assert np.array_equal(canon(v[t]), canon(kv[kt]))
    lo, hi = geo.bbox(shape)
    assert np.allclose(v.min(axis=0), lo, atol=1e-9) and np.allclose(v.max(axis=0), hi, atol=1e-9)


def test_faces_that_will_not_mesh_are_counted():
    """prepare records how many faces the coarse mesh leaves out: a bare infinite plane has no mesh."""
    from build123d import Box
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from OCP.TopoDS import TopoDS_Compound

    from jig.snapshot import geometry as geo

    block = Box(10, 10, 10).wrapped
    _v, t, left_out = geo.mesh_counted(block, 0.5, 30)
    assert left_out == 0 and len(t) == 12
    both = TopoDS_Compound()
    b = BRep_Builder()
    b.MakeCompound(both)
    b.Add(both, block)
    b.Add(both, BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, 50), gp_Dir(0, 0, 1))).Face())
    v2, t2, left_out = geo.mesh_counted(both, 0.5, 30)
    assert left_out == 1 and len(t2) == 12
    assert [len(x) for x in geo.mesh(both, 0.5, 30)] == [len(v2), len(t2)]
