"""Neutral solid recipes: a few primitives and booleans that both build123d (here) and a Fusion
script (later) can build the same way. Coordinates are in the part frame, mm.

    box       min_mm, max_mm                         axis-aligned box
    cylinder  base_mm, axis, radius_mm, length_mm    from base along a unit axis
    prism     plane (xy|yz|xz), points_mm, from_mm, to_mm
              a closed polygon of (x, y), (y, z) or (x, z) points, extruded along +z, +x or +y
              from from_mm to to_mm
    union     items
    cut       base, tools                            base minus the union of tools
    thread    radius_mm, length_mm, pitch_mm, depth_mm, z0_mm
              a threaded rod along +z from z0: a core of the radius with a triangular thread
              of the depth swept along a helix (freeform faces, like a modelled screw thread)
    spline_revolve  points_mm (r, z)               a closed spline through the points, revolved
              about the z axis (a tyre: freeform faces of revolution)

Every recipe but thread and spline_revolve maps to a Fusion sketch plus extrude (cylinders: a
circle on a plane normal to the axis), and union/cut to combine features. Those two are for the
dense scale variant, which is never built in Fusion.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Vec3 = tuple[float, float, float]


class _R(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class BoxR(_R):
    op: Literal["box"] = "box"
    min_mm: Vec3
    max_mm: Vec3


class CylinderR(_R):
    op: Literal["cylinder"] = "cylinder"
    base_mm: Vec3
    axis: Vec3
    radius_mm: float
    length_mm: float


class PrismR(_R):
    op: Literal["prism"] = "prism"
    plane: Literal["xy", "yz", "xz"]
    points_mm: tuple[tuple[float, float], ...]
    from_mm: float
    to_mm: float


class UnionR(_R):
    op: Literal["union"] = "union"
    items: tuple[Recipe, ...]


class CutR(_R):
    op: Literal["cut"] = "cut"
    base: Recipe
    tools: tuple[Recipe, ...]


class ThreadR(_R):
    op: Literal["thread"] = "thread"
    radius_mm: float
    length_mm: float
    pitch_mm: float
    depth_mm: float
    z0_mm: float = 0.0


class SplineRevolveR(_R):
    op: Literal["spline_revolve"] = "spline_revolve"
    points_mm: tuple[tuple[float, float], ...]


Recipe = Annotated[BoxR | CylinderR | PrismR | UnionR | CutR | ThreadR | SplineRevolveR, Field(discriminator="op")]
UnionR.model_rebuild()
CutR.model_rebuild()


# ---------------------------------------------------------------- helpers for writing recipes


def box(lo, hi) -> BoxR:
    return BoxR(min_mm=tuple(float(v) for v in lo), max_mm=tuple(float(v) for v in hi))


def cyl(base, axis, radius: float, length: float) -> CylinderR:
    return CylinderR(base_mm=tuple(float(v) for v in base), axis=tuple(float(v) for v in axis), radius_mm=float(radius), length_mm=float(length))


def cyl_x(x0: float, x1: float, y: float, z: float, r: float) -> CylinderR:
    return cyl((x0, y, z), (1, 0, 0), r, x1 - x0)


def cyl_y(y0: float, y1: float, x: float, z: float, r: float) -> CylinderR:
    return cyl((x, y0, z), (0, 1, 0), r, y1 - y0)


def cyl_z(z0: float, z1: float, x: float, y: float, r: float) -> CylinderR:
    return cyl((x, y, z0), (0, 0, 1), r, z1 - z0)


def union(*items) -> UnionR:
    return UnionR(items=tuple(items))


def cut(base, *tools) -> CutR:
    return CutR(base=base, tools=tuple(tools))


def prism(plane: str, points, z0: float, z1: float) -> PrismR:
    return PrismR(plane=plane, points_mm=tuple((float(a), float(b)) for a, b in points), from_mm=float(z0), to_mm=float(z1))


# ---------------------------------------------------------------- build123d builder


def build(recipe: Recipe):
    """Build a recipe with build123d; returns a build123d Part/Solid (one solid expected)."""
    from build123d import (
        Axis,
        Box,
        Compound,
        Cylinder,
        Helix,
        Line,
        Location,
        Plane,
        Polygon,
        Polyline,
        Pos,
        Spline,
        Vector,
        Wire,
        extrude,
        make_face,
        revolve,
        sweep,
    )

    def go(r):
        if isinstance(r, BoxR):
            lo, hi = Vector(*r.min_mm), Vector(*r.max_mm)
            size = hi - lo
            if min(size.X, size.Y, size.Z) <= 0:
                raise ValueError(f"box with non-positive size {tuple(size)}")
            return Pos(*((lo + hi) * 0.5)) * Box(size.X, size.Y, size.Z)
        if isinstance(r, CylinderR):
            ax = Vector(*r.axis).normalized()
            base = Vector(*r.base_mm)
            centre = base + ax * (r.length_mm / 2)
            plane = Plane(origin=centre, z_dir=ax)
            return Location(plane) * Cylinder(r.radius_mm, r.length_mm)
        if isinstance(r, PrismR):
            w = r.from_mm
            if r.plane == "xy":
                pts = [Vector(u, v, w) for u, v in r.points_mm]
                n = Vector(0, 0, 1)
            elif r.plane == "yz":
                pts = [Vector(w, u, v) for u, v in r.points_mm]
                n = Vector(1, 0, 0)
            else:
                pts = [Vector(u, w, v) for u, v in r.points_mm]
                n = Vector(0, 1, 0)
            face = make_face(Polyline(*pts, close=True))
            return extrude(face, amount=r.to_mm - r.from_mm, dir=n)
        if isinstance(r, ThreadR):
            helix = Helix(r.pitch_mm, r.length_mm, r.radius_mm)
            prof = Plane(origin=helix @ 0, x_dir=(1, 0, 0), z_dir=helix % 0) * Polygon(
                (0, -0.43 * r.pitch_mm), (r.depth_mm, 0), (0, 0.43 * r.pitch_mm), align=None)
            core = Pos(0, 0, r.length_mm / 2) * Cylinder(r.radius_mm + 0.01, r.length_mm)
            return Pos(0, 0, r.z0_mm) * (core + sweep(prof, path=helix, is_frenet=True))
        if isinstance(r, SplineRevolveR):
            pts = [Vector(x, 0, z) for x, z in r.points_mm]
            prof = make_face(Wire([Spline(*pts), Line(pts[-1], pts[0])]))
            return revolve(prof, Axis.Z, 360)
        if isinstance(r, UnionR):
            parts = [go(i) for i in r.items]
            out = parts[0]
            for p in parts[1:]:
                out = out + p
            return out
        if isinstance(r, CutR):
            base = go(r.base)
            if not r.tools:
                return base
            tools = [go(t) for t in r.tools]
            return base - Compound(tools)
        raise TypeError(f"unknown recipe {type(r).__name__}")

    return go(recipe)
