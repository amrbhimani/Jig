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


def read_stl_solid(path: Path, tolerance_mm: float = 1e-4) -> TopoDS_Shape:
    """A closed triangle mesh (STL) as a polyhedral solid: triangles sewn into one shell, made a
    solid, oriented outward. Raises if the mesh is not one closed shell."""
    from OCP.BRepBuilderAPI import (
        BRepBuilderAPI_MakeShapeOnMesh,
        BRepBuilderAPI_MakeSolid,
        BRepBuilderAPI_Sewing,
    )
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.OSD import OSD_Path
    from OCP.RWStl import RWStl
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopAbs import TopAbs_SHELL

    _quiet()
    path = Path(path)
    head = path.read_bytes()[:84] if path.is_file() else b""
    # Binary if the size fits the triangle count. OpenCascade's own guess takes a binary file whose
    # bytes all look like text (simple coordinates) for ASCII, so read binary files explicitly.
    binary = len(head) == 84 and path.stat().st_size == 84 + 50 * int.from_bytes(head[80:84], "little")
    tri = RWStl.ReadBinary_s(OSD_Path(str(path))) if binary else RWStl.ReadFile_s(str(path))
    if tri is None or tri.NbTriangles() == 0:
        raise JigError("stl_read_failed", "could not read the STL file", path=str(path))
    faces = BRepBuilderAPI_MakeShapeOnMesh(tri)
    faces.Build()
    sew = BRepBuilderAPI_Sewing(tolerance_mm)
    sew.Add(faces.Shape())
    sew.Perform()
    shells = []
    ex = TopExp_Explorer(sew.SewedShape(), TopAbs_SHELL)
    while ex.More():
        shells.append(TopoDS.Shell(ex.Current()))
        ex.Next()
    if len(shells) != 1 or sew.NbFreeEdges() > 0:
        raise JigError("stl_not_closed", "the STL mesh is not one closed shell", path=str(path), shells=len(shells),
                       free_edges=sew.NbFreeEdges())
    fix = ShapeFix_Solid(BRepBuilderAPI_MakeSolid(shells[0]).Solid())
    fix.Perform()
    solid = fix.Solid()
    if not BRepCheck_Analyzer(solid).IsValid():
        raise JigError("stl_not_closed", "the solid made from the STL mesh is not valid", path=str(path))
    return solid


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
    """Coarse triangle mesh: (N, 3) float32 vertices and (M, 3) uint32 triangles, outward normals."""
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
        if tri is not None:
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
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.uint32)
    return np.concatenate(verts).astype(np.float32), np.concatenate(tris).astype(np.uint32)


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


def volume_and_centroid(shape: TopoDS_Shape) -> tuple[float, tuple[float, float, float]]:
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(unwrap(shape), p)
    c = p.CentreOfMass()
    return p.Mass(), (c.X(), c.Y(), c.Z())


def area(shape: TopoDS_Shape) -> float:
    p = GProp_GProps()
    BRepGProp.SurfaceProperties_s(unwrap(shape), p)
    return p.Mass()


def measure(shape: TopoDS_Shape, densities_g_per_cm3: list[float | None] | None = None) -> dict:
    """Volume, bounding box, face count and centre of mass of a component's geometry.

    The centre of mass is weighted by each body's density when all densities are known,
    otherwise by volume. Returns plain floats with unit-suffixed keys.
    """
    s = unwrap(shape)
    bodies = solids(s)
    vols, cents = [], []
    for b in bodies:
        v, c = volume_and_centroid(b)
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
