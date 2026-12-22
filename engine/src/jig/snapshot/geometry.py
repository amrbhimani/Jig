"""Exact-geometry IO and measurement for snapshots: STEP, BREP (text and binary), coarse meshes.

Imports OpenCascade at module import time; import this module lazily from CLI code.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from OCP.BinTools import BinTools
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.Message import Message, Message_Gravity
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Shape

from jig.core import JigError

# ---------------------------------------------------------------- shapes


def make_compound(shapes: list[TopoDS_Shape]) -> TopoDS_Compound:
    comp = TopoDS_Compound()
    b = BRep_Builder()
    b.MakeCompound(comp)
    for s in shapes:
        b.Add(comp, s)
    return comp


def solids(shape: TopoDS_Shape) -> list[TopoDS_Shape]:
    """Solids of a shape in file order (a body is one solid)."""
    out = []
    exp = TopExp_Explorer(shape, TopAbs_SOLID)
    while exp.More():
        out.append(exp.Current())
        exp.Next()
    return out


def unwrap(shape) -> TopoDS_Shape:
    """Accept a build123d shape or a raw TopoDS_Shape."""
    return getattr(shape, "wrapped", shape)


# ---------------------------------------------------------------- files


def _quiet() -> None:
    """Stop OpenCascade printing STEP progress to stdout (CLI output must be one JSON document)."""
    printers = Message.DefaultMessenger_s().Printers()
    for i in range(printers.Length()):
        printers.Value(i + 1).SetTraceLevel(Message_Gravity.Message_Fail)


def write_step(shape: TopoDS_Shape, path: Path) -> None:
    _quiet()
    Interface_Static.SetCVal_s("write.step.unit", "MM")
    Interface_Static.SetCVal_s("write.step.schema", "AP214IS")
    w = STEPControl_Writer()
    if w.Transfer(unwrap(shape), STEPControl_AsIs) != IFSelect_RetDone:
        raise JigError("step_write_failed", "could not convert the shape to STEP", path=str(path))
    if w.Write(str(path)) != IFSelect_RetDone:
        raise JigError("step_write_failed", "could not write the STEP file", path=str(path))


def read_step(path: Path) -> TopoDS_Shape:
    _quiet()
    r = STEPControl_Reader()
    if r.ReadFile(str(path)) != IFSelect_RetDone:
        raise JigError("step_read_failed", "could not read the STEP file", path=str(path))
    r.TransferRoots()
    shape = r.OneShape()
    if shape is None or shape.IsNull():
        raise JigError("step_read_failed", "STEP file has no shape", path=str(path))
    return shape


def write_brep(shape: TopoDS_Shape, path: Path) -> None:
    """Binary BREP if the suffix is .bbrep, text BREP otherwise."""
    s = unwrap(shape)
    if path.suffix == ".bbrep":
        ok = BinTools.Write_s(s, str(path))
    else:
        ok = BRepTools.Write_s(s, str(path))
    if ok is False:
        raise JigError("brep_write_failed", "could not write the BREP file", path=str(path))


def read_brep(path: Path) -> TopoDS_Shape:
    shape = TopoDS_Shape()
    if path.suffix == ".bbrep":
        ok = BinTools.Read_s(shape, str(path))
    else:
        ok = BRepTools.Read_s(shape, str(path), BRep_Builder())
    if ok is False or shape.IsNull():
        raise JigError("brep_read_failed", "could not read the BREP file", path=str(path))
    return shape


def stl_triangles(path: Path) -> np.ndarray:
    """The triangles of an STL file, (M, 3, 3) float64, binary or ASCII."""
    path = Path(path)
    data = path.read_bytes()
    if len(data) >= 84 and len(data) == 84 + 50 * int.from_bytes(data[80:84], "little"):
        rec = np.frombuffer(data, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84)
        return rec["v"].astype(np.float64)
    text = data.decode("ascii", errors="replace")
    vals = [float(x) for line in text.splitlines() if line.strip().startswith("vertex") for x in line.split()[1:4]]
    if not vals or len(vals) % 9:
        raise JigError("stl_read_failed", "could not read the STL file", path=str(path))
    return np.asarray(vals, np.float64).reshape(-1, 3, 3)


def stl_closed(tri: np.ndarray) -> tuple[bool, float]:
    """Whether a triangle soup is one closed, consistently oriented surface (every edge used once
    in each direction), and its signed volume (positive when the normals point out)."""
    pts, inv = np.unique(np.round(tri.reshape(-1, 3), 6), axis=0, return_inverse=True)
    f = inv.reshape(-1, 3).astype(np.int64)
    a = f.reshape(-1)
    b = f[:, [1, 2, 0]].reshape(-1)
    n = len(pts)
    fwd = a * n + b
    rev = b * n + a
    closed = len(np.unique(fwd)) == len(fwd) and bool(np.isin(fwd, rev).all())
    v0, v1, v2 = tri[:, 0], tri[:, 1], tri[:, 2]
    vol = float(np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() / 6.0)
    return closed, vol


def read_stl_solid(path: Path, tolerance_mm: float = 1e-4) -> TopoDS_Shape:
    """A closed triangle mesh (STL) as a polyhedral solid, one planar face per triangle, oriented
    outward. Raises if the mesh is not one closed, consistently oriented surface."""
    from OCP.BRepBuilderAPI import (
        BRepBuilderAPI_MakeShapeOnMesh,
        BRepBuilderAPI_MakeSolid,
        BRepBuilderAPI_Sewing,
    )
    from OCP.OSD import OSD_Path
    from OCP.RWStl import RWStl
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopoDS import TopoDS_Shell, TopoDS_Solid

    _quiet()
    path = Path(path)
    if not path.is_file():
        raise JigError("stl_read_failed", "STL file not found", path=str(path))
    tri = stl_triangles(path)
    closed, vol = stl_closed(tri)
    if not closed:
        raise JigError("stl_not_closed", "the STL mesh is not one closed, consistently oriented surface", path=str(path))
    data = path.read_bytes()[:84]
    binary = len(data) == 84 and path.stat().st_size == 84 + 50 * int.from_bytes(data[80:84], "little")
    # Read binary files explicitly: OpenCascade's own guess takes a binary file whose bytes all look
    # like text (simple coordinates) for ASCII.
    mesh = RWStl.ReadBinary_s(OSD_Path(str(path))) if binary else RWStl.ReadFile_s(str(path))
    if mesh is None or mesh.NbTriangles() == 0:
        raise JigError("stl_read_failed", "could not read the STL file", path=str(path))
    faces = BRepBuilderAPI_MakeShapeOnMesh(mesh)
    faces.Build()
    b = BRep_Builder()
    if mesh.NbTriangles() == len(tri):
        # Faces built on one triangulation already share their edges: no sewing needed (sewing a
        # million triangles takes minutes).
        shell = TopoDS_Shell()
        b.MakeShell(shell)
        ex = TopExp_Explorer(faces.Shape(), TopAbs_FACE)
        while ex.More():
            b.Add(shell, ex.Current())
            ex.Next()
        solid = TopoDS_Solid()
        b.MakeSolid(solid)
        b.Add(solid, shell)
    else:  # the reader dropped degenerate triangles: sew what is left
        sew = BRepBuilderAPI_Sewing(tolerance_mm)
        sew.Add(faces.Shape())
        sew.Perform()
        ex = TopExp_Explorer(sew.SewedShape(), TopAbs_SHELL)
        shells = []
        while ex.More():
            shells.append(TopoDS.Shell(ex.Current()))
            ex.Next()
        if len(shells) != 1:
            raise JigError("stl_not_closed", "the STL mesh is not one closed shell", path=str(path), shells=len(shells))
        solid = BRepBuilderAPI_MakeSolid(shells[0]).Solid()
    if vol < 0:
        solid.Reverse()
    return solid


def stl_mesh(paths: list[Path]) -> tuple[np.ndarray, np.ndarray]:
    """The coarse mesh of the solids read_stl_solids makes, straight from the files: one planar
    face per triangle, so the same triangles meshing that solid gives (outward, each with its
    own three vertices), without meshing or bounding hundreds of thousands of faces in the kernel."""
    parts = []
    for p in paths:
        tri = stl_triangles(Path(p))
        _closed, vol = stl_closed(tri)
        if vol < 0:
            tri = tri[:, [0, 2, 1]]
        area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        parts.append(tri[area > 0])  # the reader drops degenerate triangles too
    corners = np.concatenate(parts).astype(np.float32) if parts else np.zeros((0, 3, 3), np.float32)
    return corners.reshape(-1, 3), np.arange(len(corners) * 3, dtype=np.uint32).reshape(-1, 3)


def read_stl_solids(paths: list[Path]) -> TopoDS_Shape:
    """One solid per STL file (one per body), as a compound when there are several."""
    shapes = [read_stl_solid(Path(p)) for p in paths]
    return shapes[0] if len(shapes) == 1 else make_compound(shapes)


def read_shape(path: Path) -> TopoDS_Shape:
    suffix = path.suffix.lower()
    if suffix in (".step", ".stp"):
        return read_step(path)
    if suffix == ".stl":
        return read_stl_solid(path)
    if suffix in (".brep", ".bbrep"):
        return read_brep(path)
    raise JigError("unknown_geometry_file", "geometry file must be .step, .stp, .stl, .brep or .bbrep", path=str(path))


# ---------------------------------------------------------------- mesh


def mesh(shape: TopoDS_Shape, tolerance_mm: float, angular_tolerance_deg: float) -> tuple[np.ndarray, np.ndarray]:
    """Coarse triangle mesh: (N, 3) float32 vertices and (M, 3) uint32 triangles, outward normals. Faces
    that will not mesh are left out: mesh_counted says how many."""
    return mesh_counted(shape, tolerance_mm, angular_tolerance_deg)[:2]


def mesh_counted(shape: TopoDS_Shape, tolerance_mm: float, angular_tolerance_deg: float) -> tuple[np.ndarray, np.ndarray, int]:
    """mesh(), and the number of faces the kernel could not mesh, which are missing from it."""
    left_out = 0
    s = unwrap(shape)
    BRepMesh_IncrementalMesh(s, tolerance_mm, False, np.radians(angular_tolerance_deg), True)
    verts: list[np.ndarray] = []
    tris: list[np.ndarray] = []
    offset = 0
    exp = TopExp_Explorer(s, TopAbs_FACE)
    while exp.More():
        face = TopoDS.Face(exp.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is None or tri.NbTriangles() == 0:
            left_out += 1
        else:
            trsf = loc.Transformation()
            n = tri.NbNodes()
            pts = np.empty((n, 3), dtype=np.float64)
            for i in range(1, n + 1):
                p = tri.Node(i).Transformed(trsf)
                pts[i - 1] = (p.X(), p.Y(), p.Z())
            m = tri.NbTriangles()
            idx = np.empty((m, 3), dtype=np.int64)
            for i in range(1, m + 1):
                idx[i - 1] = tri.Triangle(i).Get()
            idx -= 1
            if face.Orientation() == TopAbs_REVERSED:
                idx = idx[:, [0, 2, 1]]
            verts.append(pts)
            tris.append(idx + offset)
            offset += n
        exp.Next()
    if not verts:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.uint32), left_out
    return np.concatenate(verts).astype(np.float32), np.concatenate(tris).astype(np.uint32), left_out


# ---------------------------------------------------------------- measurement


def face_count(shape: TopoDS_Shape) -> int:
    m = IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher()
    TopExp.MapShapes_s(unwrap(shape), TopAbs_FACE, m)
    return m.Extent()


def bbox(shape: TopoDS_Shape) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Tight bounding box from the exact geometry (not the enlarged default box)."""
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(unwrap(shape), b, False, False)
    if b.IsVoid():
        raise JigError("empty_shape", "shape has no geometry to bound")
    lo, hi = b.CornerMin(), b.CornerMax()
    return (lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z())


def mesh_bbox(shape: TopoDS_Shape, deflection_mm: float = 0.002) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Bounding box of a fine triangulation. Its vertices lie on the faces, so it is never larger
    than the shape and at most deflection_mm smaller. bbox() can be loose on trimmed freeform faces
    (seen: 6.5 mm on a real part); this is the check for that."""
    v, _ = mesh(shape, deflection_mm, 5)
    if not len(v):
        raise JigError("empty_shape", "shape has no faces to mesh")
    v = v.astype(float)
    return tuple(float(x) for x in v.min(axis=0)), tuple(float(x) for x in v.max(axis=0))


def is_valid(shape: TopoDS_Shape) -> bool:
    from OCP.BRepCheck import BRepCheck_Analyzer

    return bool(BRepCheck_Analyzer(unwrap(shape)).IsValid())


def volume_and_centroid(shape: TopoDS_Shape, eps: float | None = None) -> tuple[float, tuple[float, float, float]]:
    """Volume and centroid. OCC's default integration has a fixed order and can be 0.5 % off on
    freeform faces (threads, tyres); pass eps (relative, e.g. 1e-6) for adaptive integration,
    several times slower."""
    p = GProp_GProps()
    if eps is None:
        BRepGProp.VolumeProperties_s(unwrap(shape), p)
    else:
        BRepGProp.VolumeProperties_s(unwrap(shape), p, eps)
    c = p.CentreOfMass()
    return p.Mass(), (c.X(), c.Y(), c.Z())


def area(shape: TopoDS_Shape) -> float:
    p = GProp_GProps()
    BRepGProp.SurfaceProperties_s(unwrap(shape), p)
    return p.Mass()


def own_solids(shape: TopoDS_Shape, bodies) -> TopoDS_Shape | None:
    """A component's own solids out of a file that also holds its children's (Fusion's STEP of a
    component with bodies and sub-components holds both): for each body, the solid closest in
    volume and centre of mass to the source's numbers. None if any body has no clear match."""
    found = []
    for b in solids(unwrap(shape)):
        v, c = volume_and_centroid(b)
        found.append((b, float(v), np.asarray(c, float)))
    picked: list[int] = []
    for body in bodies:
        if not body.volume_mm3 or body.com_mm is None:
            return None
        best, score = None, None
        for k, (_, v, c) in enumerate(found):
            if k in picked:
                continue
            dv = abs(v - body.volume_mm3) / body.volume_mm3
            dc = float(np.linalg.norm(c - np.asarray(body.com_mm, float)))
            if dv > 0.01 or dc > 0.5:
                continue
            sc = dv * 100 + dc
            if score is None or sc < score:
                best, score = k, sc
        if best is None:
            return None
        picked.append(best)
    chosen = [found[k][0] for k in picked]
    return chosen[0] if len(chosen) == 1 else make_compound(chosen)


def measure(shape: TopoDS_Shape, densities_g_per_cm3: list[float | None] | None = None, eps: float | None = None) -> dict:
    """Volume, bounding box, face count and centre of mass of a component's geometry.

    The centre of mass is weighted by each body's density when all densities are known,
    otherwise by volume. eps: adaptive integration, as in volume_and_centroid. Returns plain floats
    with unit-suffixed keys.
    """
    s = unwrap(shape)
    bodies = solids(s)
    vols, cents = [], []
    for b in bodies:
        v, c = volume_and_centroid(b, eps)
        vols.append(v)
        cents.append(c)
    total = float(sum(vols))
    weights = list(vols)
    mass_g = None
    if densities_g_per_cm3 and len(densities_g_per_cm3) == len(bodies) and all(d is not None for d in densities_g_per_cm3):
        weights = [v * d for v, d in zip(vols, densities_g_per_cm3)]
        mass_g = float(sum(weights)) / 1000.0
    wsum = float(sum(weights))
    if wsum > 0:
        com = tuple(float(sum(w * c[i] for w, c in zip(weights, cents)) / wsum) for i in range(3))
    else:
        com = (0.0, 0.0, 0.0)
    lo, hi = bbox(s)
    return {
        "body_count": len(bodies),
        "volume_mm3": total,
        "body_volumes_mm3": [float(v) for v in vols],
        "bbox_min_mm": lo,
        "bbox_max_mm": hi,
        "face_count": face_count(s),
        "com_mm": com,
        "mass_g": mass_g,
    }
